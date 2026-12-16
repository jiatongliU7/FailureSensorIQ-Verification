import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from workflow import auto
from workflow.run import literature_settings


class AutomaticLauncherTests(unittest.TestCase):
    def test_bundled_configuration_is_portable_and_uncached(self):
        cfg=literature_settings(auto.ROOT/'workflow/ollama.auto.json')
        self.assertFalse(cfg.model_cache)
        self.assertEqual(cfg.model_backend,'ollama')
        for path in cfg.corpus_paths:
            self.assertTrue(Path(path).is_file())
            paper=json.loads(Path(path).read_text())
            self.assertFalse(paper['synthetic_demo'])
            self.assertTrue(paper['url'].startswith('https://www.mdpi.com/'))

    @patch.object(auto,'run_workflow',return_value=0)
    @patch.object(auto,'ensure_model')
    def test_fresh_launcher_never_resumes_and_generates_unique_outputs(self,ensure,run):
        self.assertEqual(auto.main([]),0)
        first=run.call_args.args[0]
        self.assertEqual(auto.main([]),0)
        second=run.call_args.args[0]
        self.assertNotIn('--resume-literature',first)
        self.assertNotIn('--literature-report',first)
        self.assertEqual(first[first.index('--literature')+1],'live')
        self.assertEqual(first[first.index('--simulation')+1],'mcp')
        self.assertEqual(first[first.index('--review-policy')+1],'model')
        self.assertNotEqual(first[first.index('--out')+1],second[second.index('--out')+1])

    @patch.object(auto,'subprocess')
    @patch.object(auto,'model_names',return_value={'qwen3:4b'})
    def test_existing_model_does_not_start_server_or_pull(self,names,subprocess):
        auto.ensure_model(SimpleNamespace(model_backend='ollama',model_base_url='http://127.0.0.1:11434',model='qwen3:4b'))
        subprocess.Popen.assert_not_called();subprocess.run.assert_not_called()

    @patch.object(auto,'model_names')
    def test_nonlocal_endpoint_rejected_before_contact(self,names):
        with self.assertRaises(ValueError):
            auto.ensure_model(SimpleNamespace(model_backend='ollama',model_base_url='https://example.com',model='qwen3:4b'))
        names.assert_not_called()

    @patch.object(auto,'run_workflow')
    @patch.object(auto,'ensure_model',side_effect=RuntimeError('Missing model'))
    def test_failed_model_setup_never_runs_or_falls_back(self,ensure,run):
        self.assertEqual(auto.main([]),2)
        run.assert_not_called()
