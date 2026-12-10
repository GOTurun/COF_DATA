#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Synthetic selection/rank tests; CLI output stays in mocked files."""
import contextlib
import io
import json
import os
import unittest
from unittest import mock

import hunt_leads
import noquote_evidence


def hit(stem, found=8, kind='main', total=10):
    return {'doi_stem': stem, 'found': found, 'of': total, 'kind': kind}


def pair(idx, doi, score):
    return {'idx': idx, 'doi': doi, 'score': score}


class SelectionTests(unittest.TestCase):
    def test_same_doi_across_halves_keeps_first_ranked_half(self):
        hits = [hit('10.1234_paper_suffix', 10, 'si'),
                hit('10.1234_paper_suffix', 9, 'main')]
        selected, duplicates = hunt_leads.select_hits(hits, 0.8, 4, 5)
        self.assertEqual(selected, [hits[0]])
        self.assertEqual(duplicates, 1)

    def test_cap_is_applied_after_doi_deduplication(self):
        hits = [hit('10.1234_z', 10), hit('10.1234_z', 10, 'si'),
                hit('10.1234_a', 9), hit('10.1234_b', 8)]
        selected, duplicates = hunt_leads.select_hits(hits, 0.8, 4, 3)
        self.assertEqual(selected, [hits[0], hits[2], hits[3]])
        self.assertEqual(duplicates, 1)

    def test_ties_are_preserved_within_cap_in_returned_order(self):
        hits = [hit('10.1234_z'), hit('10.1234_a'), hit('10.1234_b'),
                hit('10.1234_b', kind='si')]
        selected, duplicates = hunt_leads.select_hits(hits, 0.8, 4, 2)
        self.assertEqual(selected, hits[:2])
        # Count qualifying duplicates across the returned list, even beyond cap.
        self.assertEqual(duplicates, 1)

    def test_thresholds_still_apply(self):
        hits = [hit('10.1234_small', 3, total=3),
                hit('10.1234_low', 7), hit('10.1234_ok', 8)]
        self.assertEqual(hunt_leads.select_hits(hits, 0.8, 4, 5), ([hits[2]], 0))
        self.assertEqual(hunt_leads.select_hits([], 0.8, 4, 5), ([], 0))

    def test_nonpositive_cap_is_rejected(self):
        for cap in (0, -1):
            with self.subTest(cap=cap), self.assertRaises(ValueError):
                hunt_leads.select_hits([], 0.8, 4, cap)


class RankTests(unittest.TestCase):
    def test_fine_pass_refuses_flat_multi_doi_input(self):
        entries = [pair(10, '10.1234/a', 10), pair(10, '10.1234/b', 9)]
        with self.assertRaisesRegex(ValueError, 'split candidates into rank files'):
            noquote_evidence.require_unique_rows(entries)
        for rank in hunt_leads.rank_pairs(entries):
            noquote_evidence.require_unique_rows(rank['rows'])

    def test_unequal_counts_preserve_numeric_hunt_order_and_union(self):
        entries = [pair(10, '10.1234/z', 10), pair(10, '10.1234/a', 9),
                   pair(10, '10.1234/b', 8), pair(2, '10.1234/z', 9),
                   pair(3, '10.1234/c', 10), pair(3, '10.1234/d', 8)]
        ranks = hunt_leads.rank_pairs(entries)
        self.assertEqual(ranks, [
            {'rows': [entries[0], entries[3], entries[4]]},
            {'rows': [entries[1], entries[5]]},
            {'rows': [entries[2]]},
        ])
        union = []
        for rank in ranks:
            idxs = [row['idx'] for row in rank['rows']]
            self.assertEqual(len(idxs), len(set(idxs)))
            union.extend((row['idx'], row['doi']) for row in rank['rows'])
        self.assertCountEqual(union, [(row['idx'], row['doi']) for row in entries])

    def test_duplicate_selected_pair_is_rejected(self):
        entry = pair(1, '10.1234/a', 10)
        with self.assertRaisesRegex(ValueError, 'selected distinct row/DOI pairs'):
            hunt_leads.rank_pairs([entry, dict(entry)])

    def test_empty_selection_has_no_ranks(self):
        self.assertEqual(hunt_leads.rank_pairs([]), [])

    def test_fine_union_preserves_same_idx_different_doi(self):
        entries = [pair(10, '10.1234/a', 10), pair(10, '10.1234/b', 9)]
        reports = [('r1.json', {'rows': {'10': dict(entries[0], status='none')}}),
                   ('r2.json', {'rows': {'10': dict(entries[1], status='review', quote='a quote')}})]
        result = hunt_leads.summarize_fine(reports, entries)
        self.assertEqual(result['pairs_scored'], 2)
        self.assertEqual(result['rows_scored'], 1)
        self.assertEqual(result['status_counts'], {'none': 1, 'review': 1})
        self.assertEqual(result['pairs_with_quote'], 1)
        with self.assertRaisesRegex(ValueError, 'missing 1'):
            hunt_leads.summarize_fine(reports[:1], entries)
        with self.assertRaisesRegex(ValueError, 'repeat row/DOI'):
            hunt_leads.summarize_fine(reports + reports[:1], entries)


class CliTests(unittest.TestCase):
    def run_cli(self, records, rank=True, overlap=False):
        # Absolute paths are only names for mocked streams; no artifacts are written.
        root = os.path.dirname(os.path.abspath(__file__))
        paths = {name: os.path.join(root, '_test_hunt_leads_' + suffix)
                 for name, suffix in [('hunt', 'input.json'), ('pairs', 'flat.json'),
                                      ('table', 'table.md'), ('json', 'report.json'),
                                      ('rank-prefix', 'rank')]}
        if overlap:
            paths['pairs'] = paths['rank-prefix'] + '_r1.json'
        argv = ['hunt_leads.py', '--max-per-row', '5']
        for name, path in paths.items():
            if name != 'rank-prefix' or rank:
                argv.extend(['--' + name, path])
        outputs = {}

        def fake_open(filename, mode='r', encoding=None):
            if mode == 'r':
                self.assertEqual(filename, paths['hunt'])
                return mock.mock_open(read_data=json.dumps(records))()
            self.assertEqual(mode, 'w')
            handle = mock.mock_open()()
            outputs[filename] = handle
            return handle

        stdout = io.StringIO()
        stderr = io.StringIO()
        with mock.patch.object(hunt_leads.sys, 'argv', argv), \
                mock.patch('builtins.open', side_effect=fake_open), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                result = hunt_leads.main()
            except SystemExit as exc:
                result = exc.code
        written = {path: ''.join(call.args[0] for call in handle.write.call_args_list)
                   for path, handle in outputs.items()}
        return result, paths, written, stdout.getvalue(), stderr.getvalue()

    def test_rank_files_reporting_and_flat_compatibility(self):
        records = [
            {'idx': 10, 'corpus_top': [hit('10.1234_z_suffix', 10),
                                     hit('10.1234_z_suffix', 9, 'si'),
                                     hit('10.1234_a', 9), hit('10.1234_b', 8),
                                     hit('10.1234_c', 8)]},
            {'idx': 2, 'corpus_top': [hit('10.1234_z_suffix', 9), hit('10.1234_d')]},
            {'idx': 3, 'corpus_top': [hit('10.1234_e')]},
        ]
        result, paths, written, stdout, stderr = self.run_cli(records)
        self.assertEqual((result, stderr), (0, ''))
        report = json.loads(written[paths['json']])
        rank_files = [paths['rank-prefix'] + '_r%d.json' % n for n in range(1, 5)]
        self.assertEqual(report['rank_files'], rank_files)
        self.assertEqual(report['pairs'], 7)
        self.assertEqual(report['distinct_row_doi_pairs'], 7)
        self.assertEqual(report['duplicate_document_half_hits_omitted'], 1)
        self.assertEqual(report['max_per_row'], 5)
        self.assertEqual([lead['ties'] for lead in report['leads'][:4]], [1, 2, 2, 2])
        self.assertIn('returned top-list only', report['ties_scope'])
        self.assertIn('not full-corpus or unlimited ties', report['ties_scope'])
        flat = json.loads(written[paths['pairs']])['rows']
        self.assertEqual(flat[0]['doi'], '10.1234/z_suffix')
        self.assertEqual(flat[0]['source'], 'recipe-hunt')
        self.assertEqual(flat[0]['tiers'], ['recipe-hunt'])
        union = []
        sizes = []
        for filename in rank_files:
            self.assertIn(filename, stdout)
            payload = json.loads(written[filename])
            self.assertEqual(set(payload), {'rows'})
            rows = payload['rows']
            sizes.append(len(rows))
            self.assertEqual(len({row['idx'] for row in rows}), len(rows))
            union.extend(rows)
        self.assertEqual(sizes, [3, 2, 1, 1])
        self.assertCountEqual(union, flat)
        self.assertIn('7 distinct row/DOI pairs', stdout)
        self.assertIn('duplicate document-half hits omitted: 1', stdout)
        self.assertIn('unique idx per rank: validated', stdout)
        self.assertIn('not full-corpus or unlimited ties', written[paths['table']])

    def test_no_prefix_keeps_only_legacy_outputs(self):
        records = [{'idx': 1, 'corpus_top': [hit('10.1234_a'), hit('10.1234_b')]}]
        result, paths, written, _, _ = self.run_cli(records, rank=False)
        self.assertEqual(result, 0)
        self.assertEqual(set(written), {paths['pairs'], paths['table'], paths['json']})
        self.assertEqual(len(json.loads(written[paths['pairs']])['rows']), 2)
        self.assertEqual(json.loads(written[paths['json']])['rank_files'], [])

    def test_overlapping_flat_and_rank_paths_fail_before_writing(self):
        records = [{'idx': 1, 'corpus_top': [hit('10.1234_a')]}]
        result, _, written, _, stderr = self.run_cli(records, overlap=True)
        self.assertEqual(result, 2)
        self.assertEqual(written, {})
        self.assertIn('output filenames overlap', stderr)

    def test_empty_report_creates_no_rank_files(self):
        result, paths, written, _, _ = self.run_cli([])
        self.assertEqual(result, 1)
        self.assertEqual(json.loads(written[paths['pairs']]), {'rows': []})
        self.assertEqual(json.loads(written[paths['json']])['rank_files'], [])
        self.assertEqual(set(written), {paths['pairs'], paths['table'], paths['json']})


if __name__ == '__main__':
    unittest.main()
