#!/usr/bin/env python3
"""Synthetic acceptance evidence only; no native manager invocation."""
import copy,hashlib,sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"update"))
from contract import FIELDS,PACKAGE,ARCH,TARGET,CHANNEL,PROFILES
from install_review import plan,reconcile,native_version
payload=b"synthetic package, not installable"
sha=hashlib.sha256(payload).hexdigest()
for fw,(ow,manager,ext) in PROFILES.items():
    m=dict(schema="1",channel=CHANNEL,package=PACKAGE,version="0.1.0-3",sequence="3",
      issued="1800000000",expires="1800000300",firmware=fw,openwrt=ow,target=TARGET,
      arch=ARCH,manager=manager,asset=f"{PACKAGE}-0.1.0-3-{fw}-{ARCH}.{ext}",
      size=str(len(payload)),sha256=sha,commit="a"*40)
    raw="".join(f"{k}={m[k]}\n" for k in FIELDS).encode()
    local=dict(firmware=fw,openwrt=ow,target=TARGET,arch=ARCH,manager=manager,package=PACKAGE,installed_version="0.1.0-2",clock_trusted=True)
    evidence=dict(manager=manager,package=PACKAGE,version="0.1.0-r3",arch=ARCH,sha256=sha,
       signature_verified=True,layout_verified=True,dependencies_satisfied=True,other_changes=[],
       rollback_sha256="b"*64,rollback_version="0.1.0-r2")
    approval=dict(manifest_sha256=hashlib.sha256(raw).hexdigest(),payload_sha256=sha,rollback_sha256="b"*64,firmware=fw,installed_version="0.1.0-2",sequence=3)
    now=1800000001
    result=plan(raw,payload,local,evidence,approval,now)
    assert result["state"]=="eligible_for_installation_review"
    def reject(where,k,v):
        args=[raw,payload,copy.deepcopy(local),copy.deepcopy(evidence),copy.deepcopy(approval),now]
        args[where][k]=v
        try:plan(*args)
        except ValueError:return
        raise AssertionError((fw,k,v))
    for k,v in [("arch","all"),("package","busybox"),("version","0.1.0-r4"),("sha256","0"*64),
       ("signature_verified",False),("layout_verified",1),("dependencies_satisfied",False),
       ("other_changes",["libc"]),("rollback_sha256",sha),("rollback_version","0.1.0-r1")]:reject(3,k,v)
    for k,v in [("manifest_sha256","0"*64),("sequence",True),("firmware","unknown"),("rollback_sha256","c"*64)]:reject(4,k,v)
    reject(2,"clock_trusted",False);reject(2,"installed_version","0.1.0-3")
    for badpayload,badnow in [(b"wrong",now),(payload,1800000300)]:
        try:plan(raw,badpayload,local,evidence,approval,badnow)
        except ValueError:pass
        else:raise AssertionError("bad payload or expiry accepted")
    assert reconcile(result,"0.1.0-r3",True,True)=="post_install_verified"
    for installed,health,complete in [("0.1.0-r2",True,True),("0.1.0-r3",False,True),("0.1.0-r3",True,False),(None,None,False)]:
        assert reconcile(result,installed,health,complete)=="owner_review_required"
print("RR-11 host install review: both profiles, approval binding, native mismatch, rollback and ambiguous outcomes PASS")
