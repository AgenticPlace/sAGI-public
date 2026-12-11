"""THOT: sagi.thot_manifest/1 for sAGI — verify, bind, identify and store manifests.

Spec: cryptoAGI/sagi engine/THOT_MANIFEST.md. Verification is offline; storing is opt-in
(thirdparty/storage) and never rewrites the manifest: the upload is recorded in a ledger.
A THOT needs no token: binding one to an iNFT stays optional, and minting is the operator's DEFER."""
from thot.manifest import (SCHEMA, Refusal, bind, canonical, cid_v1_raw, dumps, facet_entry,  # noqa: F401
                           file_identity, identity, roots, rung_of, verify)
