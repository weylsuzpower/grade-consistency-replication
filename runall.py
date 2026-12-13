import subprocess, re, itertools, json
res={}
props=["ApprovalPreservation","PublicationUniqueness","CentralPrefix","Convergence"]
for w in ["w3","w4"]:
  for A,I,O in itertools.product([True,False],repeat=3):
    tag=f"{w}_{'A' if A else 'a'}{'I' if I else 'i'}{'O' if O else 'o'}"
    base=open(f"MC_{tag}.cfg").read().split("SPECIFICATION")[0]
    row={}
    for p in props:
      cfg=base+"SPECIFICATION Spec\n"+("PROPERTIES "+p if p=="Convergence" else "INVARIANTS TypeOK "+p)+"\n"
      open("tmp.cfg","w").write(cfg)
      out=subprocess.run(["java","-XX:+UseParallelGC","-cp","tla2tools.jar","tlc2.TLC","-workers","4","-deadlock","-config","tmp.cfg",f"MC_{tag}.tla"],capture_output=True,text=True,timeout=120).stdout
      ok="No error has been found" in out
      st=re.search(r"(\d+) distinct states found",out)
      trace=len(re.findall(r"^State \d+:",out,re.M))
      row[p]=("ok" if ok else f"FAIL(trace {trace})", st.group(1) if st else "?")
      if not ok: open(f"cex_{tag}_{p}.txt","w").write(out)
    res[tag]=row; print(tag,{k:v[0] for k,v in row.items()},row[props[0]][1],flush=True)
json.dump(res,open("results.json","w"),indent=1)
