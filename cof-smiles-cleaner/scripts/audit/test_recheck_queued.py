import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import apply_body_audit as G
import naming_regression as N
import recheck_queued as R
import recipe_alias_case as A


class ExactCutsTests(unittest.TestCase):
    def setUp(self):
        self.rows = [{'cof_name': 'COF-X (variant)', 'paper_doi': None}]
        self.text = 'Before. Synthesis of COF-X. ' + 'A reagent was heated for 24 hours. ' * 3 + 'Product recovered. After.'
        self.spec = {'idx': 0, 'doi': '10.1000/example', 'src': 'body',
                     'start': 'Synthesis of COF-X.', 'end': 'Product recovered.',
                     'section': 'Synthesis'}

    def cut(self, text=None, specs=None):
        with patch.object(G, 'load_body_file', return_value=(text or self.text, 'cache')):
            return R.exact_cuts(specs or [self.spec], self.rows)

    def test_continuous_default_cache(self):
        job = self.cut()[0]
        self.assertEqual(job['quote'], self.text[slice(*job['offsets'])])
        self.assertEqual(job['text_file'], 'cache')
        self.assertNotIn('Before.', job['quote'])
        self.assertNotIn('After.', job['quote'])

    def test_case_insensitive_literal_name(self):
        self.rows[0]['cof_name'] = 'cof-x'
        self.assertEqual(len(self.cut()), 1)

    def test_existing_doi_refused(self):
        self.rows[0]['paper_doi'] = '10.1000/existing'
        with self.assertRaisesRegex(ValueError, 'already has a DOI'):
            self.cut()

    def test_duplicate_row_refused(self):
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.cut(specs=[self.spec, self.spec])

    def test_missing_or_repeated_start_refused(self):
        for text in ['No start.', self.text + self.text]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'start is not unique'):
                self.cut(text=text)

    def test_end_before_start_refused(self):
        with self.assertRaisesRegex(ValueError, 'end is not unique'):
            self.cut(text='Product recovered. Synthesis of COF-X. ' + 'x' * 100)

    def test_repeated_end_refused(self):
        with self.assertRaisesRegex(ValueError, 'end is not unique'):
            self.cut(text=self.text + ' Product recovered.')

    def test_endpoint_inside_start_refused(self):
        self.spec['end'] = 'Synthesis'
        with self.assertRaisesRegex(ValueError, 'end precedes'):
            self.cut()

    def test_short_quote_refused(self):
        with self.assertRaisesRegex(ValueError, 'length or literal-name'):
            self.cut(text='Synthesis of COF-X. Product recovered.')

    def test_missing_or_linebroken_name_refused(self):
        for name in ['Another COF', 'COF- X']:
            self.rows[0]['cof_name'] = name
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'literal-name'):
                self.cut()

    def test_gate1_reject_retains_reason(self):
        text = '\n===== UPDATES =====\n  [1] COF-X\ntotals: accepted=1 rejected=1\n===== REJECTED =====\n  [2] COF-Y: quote not verbatim\n===== QUOTES =====\n  [3] ignored\n'
        accepted, rejected = R.gate1_lines(text)
        self.assertEqual(accepted, [1])
        self.assertEqual(R.gate1_status(2, accepted, rejected, {2: {}}), 'COF-Y: quote not verbatim')
        self.assertEqual(R.gate1_status(4, accepted, rejected, {}), 'not-cut')

    def test_old_output_prevents_subprocess(self):
        with tempfile.TemporaryDirectory() as directory:
            out = os.path.join(directory, 'old.json')
            with open(out, 'w', encoding='utf-8') as f:
                f.write('[]')
            with patch.object(R.subprocess, 'run') as run:
                with self.assertRaises(FileExistsError):
                    R.run('cut_si_jobs.py', out, {}, os.path.join(directory, 'log.txt'))
                run.assert_not_called()


class AliasScoreTests(unittest.TestCase):
    def test_recipe_excludes_cell_and_pxrd(self):
        values = [{'field': 'cell.alpha'}, {'field': 'pxrd.1'}, {'field': 'temperature'}]
        with patch.object(A.C, 'values', return_value=values), \
                patch.object(A.C, 'check', return_value=([values[2]], [])) as check:
            result = A.recipe_score({}, '120 C')
            self.assertEqual(check.call_args.args[1], [values[2]])
            self.assertEqual((result['present'], result['values']), (1, 1))

    def test_ligand_tokens_do_not_match_inside_names(self):
        self.assertTrue(A.token('a TFPB and NBPDA reaction', 'NBPDA'))
        self.assertFalse(A.token('a TFPB and NBPDA reaction', 'PDA'))

    def test_alias_is_measurement_not_write_permission(self):
        import hashlib
        raw = b'Synthesis of Paper-COF from TFPB and NBPDA.\r\n120 C for 30 min. End.'
        rows = [{'cof_name': 'Curated-COF', 'ligands': [{'name': 'TFPB'}, {'name': 'NBPDA'}]},
                {'cof_name': 'Sparse-COF', 'ligands': []},
                {'cof_name': 'Other-COF', 'ligands': [{'name': 'PDA'}]}]
        spec = {'idx': 0, 'src': 'si', 'doi': '10.1000/example',
                'start': 'Synthesis of Paper-COF', 'end': 'End.',
                'paper_label': 'Paper-COF', 'ligand_tokens': ['TFPB', 'NBPDA']}
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, 'cache.txt')
            with open(path, 'wb') as f:
                f.write(raw)
            with patch.object(G, 'load_body_file', return_value=(G.match_norm(raw.decode()), 'cache.txt')), \
                    patch.object(A.T, 'texts', return_value=[path]), \
                    patch.object(A.I, 'marks', return_value=(True, False, 'printed')), \
                    patch.object(A, 'recipe_score', side_effect=lambda row, text: {
                        'values': 3 if row['cof_name'] == 'Sparse-COF' else 4,
                        'present': 3 if row['cof_name'] == 'Sparse-COF' else 4}):
                result = A.measure(rows, spec)
        self.assertFalse(result['write_allowed'])
        self.assertFalse(result['literal_db_name_in_quote'])
        self.assertEqual(result['numeric_and_ligand_token_rows'], [0])
        self.assertEqual(len(result['numeric_collisions']), 2)
        self.assertEqual(result['database_rows'], 3)
        self.assertEqual(result['cache_sha256'], hashlib.sha256(raw).hexdigest())


class NamingContractTests(unittest.TestCase):
    """H's registered-loader route and K's unittest help recognition, falsifiably."""

    PRODUCER = ('import apply_body_audit as G\n'
                'def cuts(spec):\n'
                '    return G.load_body_file(spec["doi"], "body")\n')
    LOADER = ('import textindex as T\n'
              'def load_body_file(doi, src):\n'
              '    return T.texts(doi, src)\n')

    @staticmethod
    def read_from(sources):
        return lambda fn: sources.get(fn, '')

    @staticmethod
    def read_disk(fn):
        path = os.path.join(N.HERE, fn)
        if not os.path.exists(path):
            return ''
        with open(path, encoding='utf-8') as f:
            return f.read()

    @staticmethod
    def routed(row):
        return bool(row['present'] and row['uses_it'] and row['naming_route'])

    def row(self, sources, fn='recheck_queued.py', want='G.load_body_file'):
        return N.producer_row(fn, want, self.read_from(sources))

    # --- H: the indirect route is accepted only for a registered, bound loader ---

    def test_registered_loader_route_passes(self):
        row = self.row({'recheck_queued.py': self.PRODUCER,
                        'apply_body_audit.py': self.LOADER})
        self.assertFalse(row['imports_naming_module'])
        self.assertEqual(row['naming_route'], 'loader:apply_body_audit.load_body_file')
        self.assertTrue(self.routed(row))

    def test_real_recheck_queued_routes_through_canonical_loader(self):
        row = N.producer_row('recheck_queued.py', N.PRODUCERS['recheck_queued.py'],
                             self.read_disk)
        self.assertEqual(row['naming_route'], 'loader:apply_body_audit.load_body_file')
        self.assertTrue(self.routed(row))

    def test_missing_registered_call_does_not_route(self):
        src = self.PRODUCER.replace('G.load_body_file(', 'G.load_body(')
        row = self.row({'recheck_queued.py': src, 'apply_body_audit.py': self.LOADER})
        self.assertFalse(row['uses_it'])
        self.assertFalse(self.routed(row))

    def test_unregistered_loader_does_not_route(self):
        src = 'import rogue_loader as G\nx = G.load_body_file("10.1/x", "body")\n'
        rogue = 'import textindex as T\ndef load_body_file(doi, src):\n    return T.texts(doi, src)\n'
        row = self.row({'recheck_queued.py': src, 'rogue_loader.py': rogue})
        self.assertIsNone(row['naming_route'])
        self.assertFalse(self.routed(row))

    def test_loader_must_keep_its_own_direct_contract(self):
        loaders = [
            self.LOADER.replace('import textindex as T\n', ''),        # dropped naming import
            self.LOADER.replace('def load_body_file(', 'def other('),  # call target undefined
            '# load_body_file mentioned, not defined\n'                # def absent, name in comment
            'import textindex as T\ndef other():\n    return T.texts("x", "main")\n',
        ]
        for loader in loaders:
            with self.subTest(loader=loader.splitlines()[0]):
                row = self.row({'recheck_queued.py': self.PRODUCER,
                                'apply_body_audit.py': loader})
                self.assertIsNone(row['naming_route'])
                self.assertFalse(self.routed(row))

    def test_alias_in_comment_is_not_an_import(self):
        src = '# import apply_body_audit as G\nx = G.load_body_file("10.1/x")\n'
        row = self.row({'recheck_queued.py': src, 'apply_body_audit.py': self.LOADER})
        self.assertIsNone(row['naming_route'])
        self.assertFalse(self.routed(row))

    def test_direct_import_and_call_rule_still_binds(self):
        want = N.PRODUCERS['extract_body_text.py']      # 'C.name_for'
        cases = [
            ('import cofnames as C\nn = C.name_for(doi)\n', 'direct', True),
            ('n = C.name_for(doi)\n', None, False),                    # call without import
            ('import cofnames as C\nn = other(doi)\n', 'direct', False),  # import without call
        ]
        for src, route, routed in cases:
            with self.subTest(src=src.splitlines()[0]):
                row = self.row({'extract_body_text.py': src},
                               fn='extract_body_text.py', want=want)
                self.assertEqual(row['naming_route'], route)
                self.assertEqual(self.routed(row), routed)

    # --- K: unittest's own help entry is recognized, hand-written writers are not ---

    def test_real_unittest_entry_is_recognized(self):
        self.assertTrue(N.unittest_help_entry(self.read_disk('test_recheck_queued.py')))
        row = N.cli_help_row('test_recheck_queued.py',
                             self.read_disk('test_recheck_queued.py'))
        self.assertTrue(row['guarded'])
        self.assertTrue(row['unittest_help_entry'])
        self.assertTrue(row['writes'])                  # the fixture write is still seen
        k = N.check_cli_help_hygiene()
        self.assertNotIn('test_recheck_queued.py', k['unguarded'])

    def test_unittest_help_cli_exits_zero_without_running_tests(self):
        proc = subprocess.run([sys.executable, os.path.join(N.HERE, 'test_recheck_queued.py'),
                               '--help'], capture_output=True, text=True, cwd=N.HERE)
        self.assertEqual(proc.returncode, 0)
        self.assertIn('usage:', proc.stdout)
        self.assertNotIn('Ran ', proc.stdout + proc.stderr)   # no fixture ran
        self.assertEqual(proc.stderr, '')

    def test_handwritten_writer_without_help_still_rejected(self):
        src = ('import os\n'
               'if __name__ == "__main__":\n'
               '    with open("out.json", "w") as f:\n'
               '        f.write("{}")\n')
        row = N.cli_help_row('writer.py', src)
        self.assertIsNotNone(row)
        self.assertFalse(row['guarded'])
        self.assertFalse(row['unittest_help_entry'])
        self.assertTrue(row['writes'])

    def test_guarded_writer_and_argparse_still_behave(self):
        guarded = ('import cli_help\n'
                   'def main():\n'
                   '    cli_help.answer_if_help(__doc__)\n'
                   '    open("out.json", "w").write("{}")\n'
                   'if __name__ == "__main__":\n'
                   '    main()\n')
        self.assertTrue(N.cli_help_row('writer.py', guarded)['guarded'])
        # built dynamically: the literal would trip K's argparse skip on this file
        self.assertIsNone(N.cli_help_row('tool.py', 'import ' + 'argparse\nopen("x", "w")\n'))

    def test_unittest_recognition_is_falsifiable(self):
        head = 'import unittest\n'
        entry = 'if __name__ == "__main__":\n    unittest.main()\n'
        cases = [
            head + 'if __name__ == "__main__":\n    open("x", "w").write("job")\n',  # writer, no unittest
            head + '# unittest.main() in a comment\nif __name__ == "__main__":\n    open("x", "w")\n',
            head + 'if __name__ == "__main__":\n    open("x", "w")\n    unittest.main()\n',  # work first
            head + 'open("x", "w").write("job")\n' + entry,             # module-level write
            head + 'job()\n' + entry,                                  # module-level bare call
            entry,                                                   # no import unittest
            head + 'class T(unittest.TestCase):\n    pass\n',          # no entry guard
        ]
        for src in cases:
            with self.subTest(src=src.replace('\n', '|')[:60]):
                self.assertFalse(N.unittest_help_entry(src))
        self.assertTrue(N.unittest_help_entry(head + 'class T(unittest.TestCase):\n    pass\n' + entry))


if __name__ == '__main__':
    unittest.main()
