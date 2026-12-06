"""The plant code agrees with the model as the paper states it.

scripts/spec_oracle.py restates each equation of the vehicle model without
calling the plant's helpers and compares the code with it on random inputs
and on every limit edge. Any change to a plant equation must be made in both
places, which is the point.
"""
from scripts import spec_oracle as O
from scripts.identify_params import params_from_json


def test_plant_matches_stated_equations():
    bad = O.check(params_from_json("data/i3_params.json"), O.load_modules(), n=1000)
    assert not bad, sorted({name for name, _ in bad})
