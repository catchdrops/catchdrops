"""Vérifie la signature OAuth 1.0a avec l'exemple officiel de la documentation X (ex-Twitter)."""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from xapi import oauth_header
h = oauth_header("POST", "https://api.twitter.com/1.1/statuses/update.json",
                 {"include_entities": "true", "status": "Hello Ladies + Gentlemen, a signed OAuth request!"},
                 "xvz1evFS4wEEPTGEFPHBog", "kAcSOqF21Fu85e7zjz7ZN2U4ZRhfV3WpwPAoE3Z7kBw",
                 "370773112-GmHxMAgYyLbNEtIKZeRNFsMKPR9EyMZeS9weJAEb", "LswwdoUaIvS8ltyTt5jkRh4J50vUPVVHtR2YPi5kE",
                 nonce="kYjzVBB8Y0ZFabxSWbWovY3uYSQ2pTgmZeNu2VS4cg", timestamp=1318622958)
sig = re.search(r'oauth_signature="([^"]+)"', h).group(1)
assert sig == "hCtSmYh%2BiHYCEqBWrE7C7hYmtUk%3D", sig
print("Signature OAuth : OK")
