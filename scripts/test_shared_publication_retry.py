import pathlib, subprocess, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts/publish-validated-commit.sh"
class RetryTest(unittest.TestCase):
    def test_conflict_and_unrelated_update(self):
        for overlap,guard,single in [(False,False,False),(True,False,False),(False,True,False),(False,False,True)]:
            with self.subTest(overlap=overlap,guard=guard,single=single), tempfile.TemporaryDirectory() as tmp:
                root=pathlib.Path(tmp)
                def run(cwd,*args,check=True):
                    return subprocess.run(args,cwd=cwd,check=check,capture_output=True,text=True)
                run(root,"git","init","--bare","remote")
                run(root,"git","clone",str(root/"remote"),"a")
                a=root/"a"
                run(a,"git","checkout","-b","main")
                for path in (a,):
                    run(path,"git","config","user.name","Test")
                    run(path,"git","config","user.email","test@example.invalid")
                (a/"data.json").write_text("initial")
                (a/"working.json").write_text("initial")
                run(a,"git","add",".")
                run(a,"git","commit","-m","initial")
                run(a,"git","push","origin","main")
                run(root,"git","clone","-b","main",str(root/"remote"),"b")
                other=root/"b"
                run(other,"git","config","user.name","Test")
                run(other,"git","config","user.email","test@example.invalid")
                (a/"data.json").write_text("local")
                run(a,"git","commit","-am","local")
                (other/("data.json" if overlap else "other.json")).write_text("remote")
                run(other,"git","add",".")
                run(other,"git","commit","-m","remote")
                run(other,"git","push","origin","main")
                (a/"working.json").write_text("uncommitted")
                args=["bash",str(SCRIPT),"--autostash"]
                if guard:args.append("other.json")
                if single:args=["env","PUBLICATION_SINGLE_ATTEMPT=1",*args]
                result=run(a,*args,check=False)
                success=not(overlap or guard or single)
                self.assertEqual((a/"working.json").read_text(),"uncommitted")
                self.assertEqual(result.returncode==0,success,result.stdout+result.stderr)
                run(other,"git","pull","--ff-only","origin","main")
                self.assertEqual((other/"data.json").read_text(),"remote" if overlap else "local" if success else "initial")
                self.assertEqual((other/"working.json").read_text(),"initial")
                if not overlap:self.assertEqual((other/"other.json").read_text(),"remote")
if __name__=="__main__":unittest.main()
