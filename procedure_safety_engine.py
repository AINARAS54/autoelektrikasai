import re
from multi_intent_engine import norm
def high_risk(query):
    return bool(re.search(r'\bhv\b|aukstos itampos|akumuliator|baterij|registr|adapt|kodav|programav|stabd|\babs\b|\bsrs\b|airbag|pinout|kontakt|saugikl|kalibr|reset|atstat',norm(query)))
SAFETY='Patikrink gamintojo saugos reikalavimus, HV izoliavimą ir kvalifikaciją, jei taikoma, maitinimo stabilumą, įrankius, būtinas pradines sąlygas ir galutinę patikrą. Nepateik nepatvirtintų pavojingų veiksmų.'
