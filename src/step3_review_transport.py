"""One-time encrypted plan transport using the already configured Gemrouter secret.
Never print credentials, derived private keys, plaintext plans, or decrypted results.
"""
import base64, json, os, sys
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
def main():
    if sys.argv[1:]==["bootstrap"]: bootstrap(); return
    if len(sys.argv)>=3 and sys.argv[1]=="run":
        plain=unseal(json.loads(Path(sys.argv[2]).read_text()))
        os.environ["STEP3_REVIEW_PLAN"]=plain.decode("ascii")
        import step3_gemrouter_review as review
        sys.argv=[sys.argv[0],"run"]+sys.argv[3:]
        review.main(); return
    raise ValueError("Invalid command")
if __name__=="__main__":
    try: main()
    except Exception as e:
        print("Transport stopped: "+type(e).__name__,flush=True)
        sys.exit(1)
