"""One-time encrypted plan transport using the already configured Gemrouter secret.
Never print credentials, derived private keys, plaintext plans, or decrypted results.
"""
import base64, csv, hashlib, io, json, os, struct, sys, zlib
from pathlib import Path
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
DOMAIN=b"innovation-management-group-7/step3/transport/v1"
def b64(b): return base64.b64encode(b).decode("ascii")
def un64(s): return base64.b64decode(s,validate=True)
def derive(secret,salt,info):
    return HKDF(algorithm=hashes.SHA256(),length=32,salt=salt,info=DOMAIN+b"/"+info).derive(secret)
def private(salt):
    s=os.environ.get("GEMR_API_KEY","").encode()
    if len(s)<16: raise ValueError("Missing or inadequate existing secret")
    return X25519PrivateKey.from_private_bytes(derive(s,salt,b"runner-private"))
def pub(k):
    return k.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)
def bootstrap():
    salt=os.urandom(32)
    print("STEP3_TRANSPORT_PUBLIC "+json.dumps({"version":1,"salt":b64(salt),"public":b64(pub(private(salt)))},separators=(",",":")),flush=True)
def seal(plain,offer):
    salt=un64(offer["salt"]); recipient=un64(offer["public"])
    if offer["version"]!=1 or len(salt)!=32 or len(recipient)!=32: raise ValueError("Invalid offer")
    ep=X25519PrivateKey.generate(); sender=pub(ep)
    key=derive(ep.exchange(X25519PublicKey.from_public_bytes(recipient)),salt,b"envelope")
    nonce=os.urandom(12)
    aad=DOMAIN+salt+recipient+sender
    return {"version":1,"salt":b64(salt),"recipient":b64(recipient),"sender":b64(sender),"nonce":b64(nonce),"ciphertext":b64(AESGCM(key).encrypt(nonce,plain,aad))}
def unseal(env):
    salt=un64(env["salt"]); recipient=un64(env["recipient"]); sender=un64(env["sender"])
    if env["version"]!=1 or len(salt)!=32 or len(recipient)!=32 or len(sender)!=32: raise ValueError("Invalid envelope")
    runner=private(salt)
    if pub(runner)!=recipient: raise ValueError("Existing secret rotated or recipient mismatch")
    key=derive(runner.exchange(X25519PublicKey.from_public_bytes(sender)),salt,b"envelope")
    return AESGCM(key).decrypt(un64(env["nonce"]),un64(env["ciphertext"]),DOMAIN+salt+recipient+sender)
def unpack_plan(payload,source="data/final/humanoid_patents_final.csv"):
    """Compact authenticated transport only. Reconstruct the original exact plan."""
    import step3_gemrouter_review as app
    raw=zlib.decompress(payload)
    if len(raw)!=32+32+100+3600: raise ValueError("Invalid compact plan size")
    key,digest,labels,positions=raw[:32],raw[32:64],raw[64:164],raw[164:]
    source_bytes=Path(source).read_bytes()
    if app.sha(source_bytes)!=app.SOURCE_SHA: raise ValueError("Source mismatch")
    rows=list(csv.DictReader(io.StringIO(source_bytes.decode("utf-8-sig"),newline="")))
    ix=struct.unpack(">1800H",positions)
    if len(set(ix))!=1800 or max(ix)>=len(rows) or max(labels)>3: raise ValueError("Invalid compact indices")
    plan={"version":1,"source_sha256":app.SOURCE_SHA,"encryption_key":b64(key),"reference":{},"batches":{}}
    for j,name in enumerate(app.BATCHES):
        rr=[]; pairs=[]
        for k,pos in enumerate(ix[j*100:(j+1)*100]):
            i=f"R{k+1:03d}" if j==0 else f"M{j*100+k+1:04d}"
            row=rows[pos]
            pairs.append([i,row["docdb_family_id"]]); rr.append({"review_id":i,"abstract_en":row["abstract_en"]})
            if j==0: plan["reference"][i]=app.LABELS[labels[k]]
        plan["batches"][name]={"pairs":pairs,"sha256":app.sha(app.canon(rr))}
    canonical=app.canon(plan)
    if hashlib.sha256(canonical).digest()!=digest: raise ValueError("Reconstructed plan differs")
    return b64(zlib.compress(canonical,9))
def main():
    if sys.argv[1:]==["bootstrap"]: bootstrap(); return
    if len(sys.argv)>=3 and sys.argv[1]=="run":
        plain=unseal(json.loads(Path(sys.argv[2]).read_text()))
        os.environ["STEP3_REVIEW_PLAN"]=unpack_plan(plain)
        import step3_gemrouter_review as review
        sys.argv=[sys.argv[0],"run"]+sys.argv[3:]
        review.main(); return
    raise ValueError("Invalid command")
if __name__=="__main__":
    try: main()
    except Exception as e:
        from step3_gemrouter_review import Stop
        if isinstance(e, Stop):
            print("STOP: "+str(e),flush=True)
            sys.exit(2)
        print("Transport stopped: "+type(e).__name__,flush=True)
        sys.exit(1)
