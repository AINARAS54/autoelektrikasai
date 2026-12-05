"""Deterministic decomposition before research; preserve every requested task."""
from multi_intent_engine import norm
import re

def tasks(query):
    q=norm(query)
    if re.search(r'akumuliator|baterij',q) and re.search(r'keis|keit|pakeis',q) and re.search(r'registr|adapt',q):
        return [('replacement','Akumuliatoriaus keitimas: tipas, paruošimas, gamyklinės saugos sąlygos, keitimas ir atkūrimas'),('registration','Akumuliatoriaus registravimas: būtinybė, diagnostikos įranga, tikslus meniu ir pradinės sąlygos')]
    return [('general',query)]
