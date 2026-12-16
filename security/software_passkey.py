"""Synthetic passkey fixture for local rehearsals."""
import hashlib
import secrets
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from fido2.cose import ES256
from fido2.utils import websafe_encode
from fido2.webauthn import Aaguid, AttestationObject, AttestedCredentialData, AuthenticatorData, CollectedClientData

class SoftwarePasskey:
    def __init__(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.id = secrets.token_bytes(24)

    def answer(self, options, purpose, *, origin, uv=True):
        challenge = options["publicKey"]["challenge"]
        flags = AuthenticatorData.FLAG.UP
        if uv:
            flags |= AuthenticatorData.FLAG.UV
        if purpose == "enroll":
            client = CollectedClientData.create(CollectedClientData.TYPE.CREATE, challenge, origin)
            credential = AttestedCredentialData.create(Aaguid.NONE, self.id, ES256.from_cryptography_key(self.key.public_key()))
            data = AuthenticatorData.create(hashlib.sha256(urlsplit(origin).hostname.encode()).digest(), flags | AuthenticatorData.FLAG.AT, 0, credential_data=credential)
            response = {"attestationObject": websafe_encode(AttestationObject.create("none", data, {}))}
        else:
            client = CollectedClientData.create(CollectedClientData.TYPE.GET, challenge, origin)
            data = AuthenticatorData.create(hashlib.sha256(urlsplit(origin).hostname.encode()).digest(), flags, 1)
            signature = self.key.sign(data + client.hash, ec.ECDSA(hashes.SHA256()))
            response = {"authenticatorData": websafe_encode(data), "signature": websafe_encode(signature)}
        response["clientDataJSON"] = websafe_encode(client)
        return {"id": websafe_encode(self.id), "rawId": websafe_encode(self.id), "type": "public-key", "response": response}
