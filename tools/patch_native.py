#!/usr/bin/env python3
"""Current native implementation: independent Oil=5 (six total fluid types).

The old substitute patch is retained only in history/Original_Project_20261105.zip.
"""
from patch_oil6 import patch as _patch


def patch(data, abi, mode='oil6', config=None):
    if mode!='oil6':
        raise ValueError('Current build supports only independent Oil=5. Legacy substitutions are not applied.')
    return _patch(data,abi,config=config)
