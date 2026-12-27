"""Exercise the actual CLI in clean processes, with an I/O tripwire."""
import json
import subprocess
import sys
import unittest
from .policy import ROOT
from validation_prep.core import digest, canonical
from .cli import OUT

BOOT = """
import os, sys, runpy
def guard(event, args):
    if event in ('open','os.listdir','os.scandir','os.walk') and args:
        name = str(args[0]).lower().replace(chr(92), '/')
        if 'data' in name.split('/') or name.endswith(('.csv','.parquet','.pbf')):
            raise AssertionError('unexpected data access')
sys.addaudithook(guard)
sys.path.insert(0, 'analysis')
"""


class Replay(unittest.TestCase):
    def child(self, script):
        child = subprocess.run([sys.executable, "-I", "-B", "-c", BOOT+script],
                               cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(child.returncode, 0, child.stderr[-1200:])
        report = OUT / child.stdout.splitlines()[-1]
        data = json.loads(report.read_bytes())
        self.assertEqual(data.pop("output_sha256"), digest(canonical(data)))
        return data

    def test_L_M_replay_and_mask(self):
        command = """
sys.argv = ['analysis/validation_runner/cli.py']
ns = runpy.run_path(sys.argv[0], run_name='__main__')
print(ns['group'].name + '/SYNTHETIC_RUN.json')
"""
        first = self.child(command)
        self.assertEqual(first["origins"], 2448)
        self.assertIsNone(first["real_winner"])
        self.assertEqual(first, self.child(command))
        variant = self.child("""
from validation_runner.cli import *
folder = OUT / uuid4().hex
folder.mkdir()
save(folder, 'SYNTHETIC_VARIANT.json', run(folder, True))
print(folder.name + '/SYNTHETIC_VARIANT.json')
""")
        self.assertEqual(abs(first["valid"] - variant["valid"]), 1)
        self.assertEqual(first["fits"], variant["fits"])
        self.assertNotEqual(first["scores"], variant["scores"])
