"""Offline regression tests. Run directly with Python and NumPy, no model download."""
import argparse
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import os
import numpy as np

S=Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0,str(S))
from common import (Problem,digest,exclusive,inventory,read,write,policy,validate_output,under,
                    engine,sha,source_inventory,scope,q41)
from recipes import demo
from judge import quality
from pipeline import gen_of,verify,bind,create,run,save,linked
from drive import cli,from_file


def invoke(*args,rc=0,exe=None):
    result=subprocess.run([sys.executable,"-B","-X","utf8",str(exe or S/"drive.py"),*map(str,args)],
                          stdin=subprocess.DEVNULL,capture_output=True,encoding="utf8",timeout=150)
    if result.returncode!=rc:
        raise AssertionError(f"{args!r} expected {rc}, got {result.returncode}\n"
                             f"{result.stdout[-700:]}\n{result.stderr[-900:]}")
    return json.loads((result.stdout if result.returncode in (0,2) else result.stderr).strip().splitlines()[-1])


class TestFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix="drive-test-")
        cls.base=Path(cls.tmp.name)
        cls.demo=S/"recipes"/"demo.py"
        cls.src=cls.demo.read_text("utf8")
        cls.job=cls.base/"good"
        cls.good=invoke("demo","--job",cls.job)
        cls.fixture=cls.base/"good-fixtures"
        cls.r=cls.base/"release"
        invoke("export","--job",cls.job,"--out",cls.r)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def put(self,filename,code):
        p=self.base/filename
        p.write_text(code,encoding="utf8")
        return p

    def clone(self,filename):
        f=self.base/filename
        shutil.copytree(self.job,f)
        return f

    def test_01_frozen_complete(self):
        state=read(self.job/"state.json")
        self.assertEqual(state["active"],1)
        self.assertEqual([x["step"] for x in state["events"]],["01","02","R","03","04","05.ref","05","06","07","08"])
        self.assertEqual(self.good["axes"]["quality"]["miou"],1)
        self.assertEqual(invoke("verify","--job",self.job)["samples"],4)
        self.assertEqual(read(self.job/"g001/05/selftest.json")["samples"],4)
        self.assertIn("独立验收",(self.job/"index.html").read_text("utf8"))

    def test_02_prediction(self):
        out=self.base/"prediction"
        reply=invoke("predict","--delivery",self.r,"--out",out,"--weights",self.fixture/"linear.npz",
                     "--samples",self.fixture/"samples",exe=self.r/"skill/scripts/drive.py")
        self.assertFalse(reply["accepted"])
        for row in (out).glob("*.npz"):
            self.assertEqual(row.read_bytes(),(self.job/"g001/06"/row.name).read_bytes())
        self.assertNotIn('href="g001/',(self.r/"history.html").read_text("utf8"))

    def test_03_missing_late_field_then_fallback(self):
        bad=self.put("omit.py",self.src.replace("    return dict(scores=raw,mask=",
             '    if path.stem=="frame3":return dict(scores=raw)\n    return dict(scores=raw,mask='))
        j=self.base/"recover"
        ret=invoke("demo","--job",j,"--candidate",bad,"--fallback",self.demo)
        self.assertEqual(ret["active"],2)
        state=read(j/"state.json")
        self.assertFalse((j/"g001/06").exists())
        self.assertEqual(state["generations"][0]["failure"],"05")
        self.assertEqual(state["generations"][1]["point"],"03")
        self.assertEqual(state["generations"][1]["links"]["R"],state["generations"][0]["links"]["R"])
        self.assertIn("EXPORT_FIELDS_CHANGED",invoke("diagnose","--generation",1,"--job",j)["error"])
        self.assertEqual(invoke("verify","--job",j)["g"],2)

    def test_04_preprocess_diff_and_repair(self):
        bad=self.put("bgr.py",self.src.replace("/np.float32(255)","/np.float32(254)"))
        j=self.base/"wrongx"
        ret=invoke("demo","--job",j,"--candidate",bad,rc=2)
        self.assertIn("INPUT_DIFF",ret["error"])
        self.assertEqual(ret["restart"],"04")
        self.assertFalse((j/"g001/05").exists())
        invoke("export","--job",j,"--out",self.base/"denied",rc=3)
        ret=invoke("repair","--job",j,"--candidate",self.demo,"--change","restore normalization")
        self.assertEqual(ret["active"],2)

    def test_05_tampered_npz(self):
        j=self.clone("tampered")
        with (j/"g001/06/0000.npz").open("ab") as f:
            f.write(b"changed")
        self.assertIn("EVIDENCE_CHANGED",invoke("verify","--job",j,rc=3)["error"])
        invoke("export","--job",j,"--out",self.base/"badexport",rc=3)

    def test_06_asset_and_code_binding(self):
        for path in ("reference.py","g001/candidate.py","g001/R/freeze.json","g001/04/inputs.json",
                     "g001/07/receipt.json","g001/05.ref/run.json"):
            j=self.clone("bind"+str(len(list(self.base.glob("bind*")))))
            with (j/path).open("ab") as f:f.write(b" ")
            invoke("verify","--job",j,rc=3)
        j=self.clone("contract")
        r=read(j/"contract.json")
        r["cfg"]["target"]="npu:0"
        write(j/"contract.json",r)
        self.assertIn("CONTRACT_CHANGED",invoke("verify","--job",j,rc=3)["error"])

    def test_07_accept_slower_correct_reject_invalid(self):
        j=self.clone("rollback")
        slow=self.put("slow.py",self.src.replace("return lambda x: x@kernel+bias",
           'return lambda x: (__import__("time").sleep(.006) or (x@kernel+bias))'))
        ret=invoke("revise","--job",j,"--candidate",slow,"--change","compatibility <script>")
        self.assertEqual((ret["active"],ret["status"]),(2,"PASSED"))
        self.assertGreater(ret["axes"]["performance"]["forward_ms"]["median"],5)
        self.assertIn("&lt;script&gt;",(j/"index.html").read_text("utf8"))
        self.assertEqual(invoke("verify","--job",j)["g"],2)
        broken=self.put("broken.py",self.src.replace("x@kernel+bias","x@kernel+bias+1"))
        self.assertEqual(invoke("revise","--job",j,"--candidate",broken,"--change","test drift",rc=2)["active"],2)
        self.assertEqual(invoke("export","--job",j,"--out",self.base/"chosen")["generation"],2)
        invoke("revise","--job",j,"--candidate",self.demo,"--change","identical",rc=3)

    def test_08_protect_unconfirmed_submission(self):
        j=self.base/"pending"
        a=cli().parse_args(["run","--recipe","demo","--target","cpu","--job",str(j),
                            "--weights",str(self.fixture/"linear.npz"),"--samples",str(self.fixture/"samples")])
        with exclusive(j):
            s=create(j,a)
            d=j/"g001/01"
            d.mkdir()
            s["pending"]={"step":"01","generation":1,"folder":"g001/01"}
            write(d/"worker.json",dict(pid=os.getpid()))
            save(j,s)
            invoke("resume","--job",j,rc=3)
        self.assertIn("UNKNOWN_SUBMISSION",invoke("resume","--job",j,rc=3)["error"])
        self.assertIn("WORKER_MAY_BE_ALIVE",invoke("reconcile","--job",j,"--stop-evidence","test",rc=3)["error"])
        self.assertFalse((j/"g002").exists())
        write(d/"exit.json",dict(code=1))
        self.assertEqual(invoke("reconcile","--job",j,"--stop-evidence","fixture closed")["status"],"BLOCKED")
        self.assertEqual(invoke("repair","--job",j,"--change","redo stopped fixture")["active"],2)

    def test_09_no_fake_npu_or_threshold(self):
        j=self.base/"noprobe"
        ret=invoke("run","--recipe","demo","--job",j,"--target","npu:0",
                   "--weights",self.fixture/"linear.npz","--samples",self.fixture/"samples",rc=2)
        self.assertEqual(ret["restart"],"R")
        self.assertIsNone(ret["active"])
        self.assertFalse((j/"g001/06").exists())
        j=self.base/"slowlimit"
        ret=invoke("demo","--job",j,"--max-forward-p95-ms","1e-9",rc=2)
        self.assertIn("performance",ret["error"])
        self.assertIsNone(ret["active"])

    def test_10_schema_policy(self):
        for k,v in [("max_errors",True),("max_errors",-1),("max_errors",.5),("layout","H,,C"),
                    ("atol",float("inf")),("rtol",-1),("rtol",False),("extra",0)]:
            p=demo.describe()
            p["outputs"]["scores"][k]=v
            with self.assertRaises(Problem):policy(p)
        p=demo.describe()
        p["schema"]=True
        with self.assertRaises(Problem):policy(p)
        p=demo.describe()
        p["outputs"]["mask"]["max_errors"]=1
        with self.assertRaises(Problem):
            validate_output({"scores":np.zeros((1,1,1),"float32"),"mask":np.zeros((1,1),"uint8")},p["outputs"])
        for val in (np.nan,np.inf):
            with self.assertRaises(Problem):
                validate_output({"scores":np.full((1,1,2),val,"float32"),"mask":np.zeros((1,1),"uint8")},demo.describe()["outputs"])
        with self.assertRaises(Problem):under(self.base,"../outside")
        with self.assertRaises(Problem):read(self.put("dupe.json",'{"key":1,"key":2}'))

    def test_11_expert_mode(self):
        step=self.base/"step.json"
        write(step,{"identity":{"step_id":"criteria-review-3"}})
        out=self.base/"expert"
        info=invoke("expert","--step-input",step,"--out",out)
        self.assertFalse(info["executed"])
        self.assertEqual(info["files"],112)
        self.assertEqual(sha(out/info["entry"]),q41()["criteria-review"])
        write(step,{"identity":{"step_id":"unknown"}})
        invoke("expert","--step-input",step,"--out",self.base/"nogo",rc=3)

    def test_12_lesson_advisory(self):
        l=self.base/"lessons/one.json"
        invoke("learn","--job",self.job,"--out",l)
        r=invoke("suggest","--job",self.job,"--from-dir",l.parent)
        self.assertFalse(r["applied"])
        self.assertEqual(len(r["items"]),1)
        rec=read(l)
        rec["observation"]["action"]="changed"
        write(l,rec)
        invoke("suggest","--job",self.job,"--from-dir",l.parent,rc=3)

    def test_13_labels_are_separate(self):
        l=self.base/"mask.npy"
        np.save(l,np.array([[-1,0],[0,1]],np.int32))
        o=self.base/"quality"
        o.mkdir()
        np.savez(o/"0000.npz",mask=np.array([[9,0],[1,1]],np.uint8))
        got=quality(dict(labels=[str(l)],ignore_label=-1,quality_key="mask",min_iou=.9),o,["a"])
        self.assertEqual(got["status"],"failed")
        self.assertAlmostEqual(got["miou"],.5)

    def test_14_task_paths_and_types(self):
        f=self.base/"bad.json"
        req=dict(schema=1,job="taskA",target="cpu",recipe="demo",samples="good-fixtures/samples",
                 weights="good-fixtures/linear.npz")
        write(f,req)
        self.assertEqual(from_file(f).job,(self.base/"taskA").resolve())
        for k,v in [("target",0),("repeat",True),("x","z"),("schema",True),("margin","0")]:
            write(f,{**req,k:v})
            with self.assertRaises(Problem):from_file(f)
        invoke("demo","--job",self.job,rc=3)

    def test_16_independent_replay(self):
        out=self.base/"replayed"
        result=invoke("replay","--job",self.job,"--delivery",self.r,"--out",out)
        self.assertTrue(result["passed"])
        self.assertEqual(result["identical"],8)
        self.assertFalse(result["new_acceptance"])
        self.assertEqual(invoke("next","--job",self.job)["action"],"COMPLETE")
        j=self.clone("changed-ledger")
        changed=read(j/"state.json")
        changed["active"]=None
        write(j/"state.json",changed)
        self.assertIn("LEDGER_CHANGED",invoke("verify","--job",j,rc=3)["error"])

    def test_15_modified_delivery(self):
        r=self.base/"modified"
        shutil.copytree(self.r,r)
        with (r/"candidate.py").open("ab") as f:f.write(b"#\n")
        got=invoke("predict","--delivery",r,"--samples",self.fixture/"samples",
                   "--weights",self.fixture/"linear.npz","--out",self.base/"tampered-predict",rc=3)
        self.assertIn("DELIVERY_CHANGED",got["error"])


    def test_17_consumer_contract(self):
        spec=dict(schema=1,quality="unmeasured",basis="independent fixture",
                  samples=[f"frame{i}.npy" for i in range(4)],outputs=demo.describe()["outputs"])
        shared=self.put("shared.py",self.src.replace(',"mask":discrete("H,W","uint8")','')
                         .replace(',mask=raw.argmax(-1).astype("uint8")',''))
        f=self.base/"scope.json"
        argv=["run","--recipe","custom","--weights",self.fixture/"linear.npz",
              "--samples",self.fixture/"samples","--target","cpu","--reference",shared,"--candidate",shared]
        invoke(*argv,"--job",self.base/"missing",rc=3)
        write(f,spec)
        j=self.base/"both-wrong"
        bad=invoke(*argv,"--requirements",f,"--job",j,rc=2)
        self.assertEqual(bad["next"]["action"],"STOP_CONTRACT")
        self.assertIn("REQUIRED_OUTPUT_SCOPE_DIFFERS",bad["error"])
        self.assertFalse((j/"g001/03").exists())
        for i,delta in enumerate(({"samples":spec["samples"][:-1]},{"quality":"required"})):
            write(f,dict(spec,**delta))
            invoke(*argv,"--requirements",f,"--job",self.base/("invalid-"+str(i)),rc=3)
        write(f,spec)
        self.assertEqual(invoke(*argv[:9],"--reference",self.demo,"--requirements",f,
                                "--job",self.base/"valid-consumer")["active"],1)

    def test_18_prediction_regression_blocks_adoption(self):
        j=self.base/"role-drift"
        bad=self.put("role.py",self.src.replace("x@kernel+bias",
            'x@kernel+bias+(1 if cfg["role"]=="predict" else 0)'))
        result=invoke("demo","--job",j,"--candidate",bad,rc=2)
        self.assertEqual(result["next"]["failed_at"],"08")
        self.assertEqual(result["next"]["issue"],"regression")
        self.assertIsNone(result["active"])
        self.assertTrue(read(j/"g001/07/acceptance.json")["passed"])
        self.assertFalse(read(j/"g001/08/regression.json")["passed"])
        invoke("export","--job",j,"--out",self.base/"rejected",rc=3)

    def test_19_multiround_routing(self):
        from exercise import exercise
        output=self.base/"loop"
        result=exercise(output)
        self.assertEqual(result["steps"],["operator","precision","regression","keep","precision"])
        self.assertEqual(result["active"],4)
        j=output/"job"
        req=invoke("next","--job",j)
        self.assertEqual(req["action"],"COMPLETE")
        self.assertEqual(invoke("loop","--job",j,"--plan",output/"plan.json")["attempted"],[])
        with (j/"g002/05/failure.txt").open("ab") as f:f.write(b"altered")
        self.assertIn("FAILURE_EVIDENCE_CHANGED",invoke("verify","--job",j,rc=3)["error"])

    def test_20_avoid_repeat_and_exhaust_budget(self):
        j=self.base/"budget"
        a=self.put("wrong_a.py",self.src.replace("x@kernel+bias","x@kernel+bias+1"))
        b=self.put("wrong_b.py",self.src.replace("x@kernel+bias","x@kernel+bias+2"))
        invoke("demo","--job",j,"--candidate",a,"--max-generations","2",rc=2)
        plan=self.base/"budget.json"
        entries=[dict(candidate=str(f),change=f.name,hypothesis="check scores",when="precision")
                 for f in (a,b,self.demo)]
        write(plan,dict(schema=1,candidates=entries[:1]))
        self.assertEqual(invoke("loop","--job",j,"--plan",plan,rc=2)["attempted"],[])
        invoke("repair","--job",j,"--candidate",a,"--change","repeat",rc=3)
        write(plan,dict(schema=1,candidates=entries))
        got=invoke("loop","--job",j,"--plan",plan,rc=2)
        self.assertEqual(got["attempted"],[2])
        self.assertEqual(got["stop"],"BUDGET_EXHAUSTED")
        invoke("repair","--job",j,"--candidate",self.demo,"--change","too late",rc=3)
        self.assertFalse((j/"g003").exists())

    def test_21_diff_and_rerun_binding(self):
        for i,file in enumerate(("changes.diff","from_reference.diff","08/regression.json","08/0000.npz")):
            j=self.clone("drift"+str(i))
            with (j/"g001"/file).open("ab") as f:f.write(b"X")
            invoke("verify","--job",j,rc=3)

    def test_22_sample_directory_growth(self):
        j=self.base/"growth"
        invoke("demo","--job",j)
        dest=self.base/"growth-fixtures/samples"
        shutil.copyfile(dest/"frame0.npy",dest/"extra.npy")
        self.assertIn("CHANGED_SAMPLE_SET",invoke("verify","--job",j,rc=3)["error"])


    def test_23_explicit_quality_not_equivalence(self):
        labels=self.base/"negative-labels"
        labels.mkdir()
        for file in (self.fixture/"labels").glob("*.npy"):
            np.save(labels/file.name,(np.load(file)+1)%3)
        argv=["run","--recipe","demo","--target","cpu","--weights",self.fixture/"linear.npz",
              "--samples",self.fixture/"samples","--labels",labels]
        result=invoke(*argv,"--job",self.base/"measured")
        self.assertEqual(result["axes"]["quality"]["status"],"measured")
        self.assertEqual(result["axes"]["quality"]["miou"],0.)
        result=invoke(*argv,"--job",self.base/"required","--min-iou",".9",rc=2)
        self.assertEqual(result["next"]["issue"],"quality")
        self.assertIsNone(result["active"])

    def test_24_replay_failure_recovery_and_receipt(self):
        j=self.clone("replay-recovery")
        r=self.base/"r24"
        invoke("export","--job",j,"--out",r)
        bad=self.base/"bad24"
        shutil.copytree(r,bad)
        with (bad/"acceptance.json").open("a") as f:f.write(" ")
        invoke("replay","--job",j,"--delivery",bad,"--out",self.base/"badout24",rc=3)
        self.assertEqual(invoke("next","--job",j)["action"],"REPLAY_FAILED")
        good=self.base/"good24"
        invoke("replay","--job",j,"--delivery",r,"--out",good)
        self.assertEqual(invoke("next","--job",j)["action"],"COMPLETE")
        with (good/"replay.json").open("a") as f:f.write(" ")
        self.assertIn("REPLAY_RECEIPT_CHANGED",invoke("next","--job",j,rc=3)["error"])


    def test_25_memory_pressure_is_not_model_failure(self):
        from pipeline import recovery
        from rsi import classify
        for step,error in [("05.ref","DefaultCPUAllocator: not enough memory"),
                           ("04","MemoryError"),("05","cannot allocate memory"),("06","out of memory")]:
            self.assertEqual(classify(step,error),"environment")
            self.assertEqual(recovery(step,error),"03")


if __name__=="__main__":
    unittest.main(verbosity=2)
