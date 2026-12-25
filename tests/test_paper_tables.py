import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import Make_paper_tables as paper


class PaperTables(unittest.TestCase):
    def build(self, *arguments):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sys, 'argv', ['Make_paper_tables.py', '--output', d, *arguments]), mock.patch.object(paper, 'figures'):
            paper.main()
            return {p.stem: p.read_text() for p in Path(d).glob('*.tex')}

    def test_every_table_is_built_from_the_archive(self):
        tables = self.build()
        self.assertEqual(set(tables), {'samples', 'slopes', 'level', 'response', 'direction', 'family', 'frozen', 'ticks', 'slope_sensitivity', 'periods', 'sensitivity', 'composition', 'excess'})
        for name, text in tables.items():
            self.assertEqual(text.count(r'\begin{table}'), 1); self.assertEqual(text.count(r'\label{tab:'), 1)
            self.assertNotRegex(text, r'\bnan\b', name)

    def test_tables_quote_the_archived_estimates(self):
        tables = self.build()
        level = pd.read_csv(paper.RUN/'later_activity_level.csv')
        for sample, group in paper.COLUMNS:
            r = paper.pick(level, sample=sample, group=group, measure='variation_5_25')
            self.assertIn(paper.interval(r.low, r.high), tables['level'])
        family = pd.read_csv(paper.REPLICATION/'fed_primary_family.csv')
        for p in family.p_holm:
            self.assertIn(paper.exact(p), tables['family'])

    def test_rounding_goes_half_up_on_the_reported_probabilities(self):
        self.assertEqual(paper.exact(.00035), '0.0004'); self.assertEqual(paper.exact(.00105), '0.0011')
        self.assertEqual(paper.together(['1', '2', '3']), '1, 2 and 3')


if __name__ == '__main__':
    unittest.main()
