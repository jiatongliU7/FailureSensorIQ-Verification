import unittest
from literature_agent.config import Settings
from literature_agent.models import HTTPModel


class Transport:
    def json(self,url,**kwargs):
        self.url,self.payload=url,kwargs['payload']
        return {'done':True,'done_reason':'stop','message':{'content':'{}'},'prompt_eval_count':5,'eval_count':2}


class ThinkingControlTests(unittest.TestCase):
    def test_false_think_is_a_top_level_api_field_and_part_of_cache_identity(self):
        cfg=Settings(model_backend='ollama',model='test',ollama_think=False)
        cfg.validate();transport=Transport();model=HTTPModel(cfg,transport)
        model.generate([],{'type':'object'})
        self.assertIs(transport.payload['think'],False)
        self.assertNotIn('think',transport.payload['options'])
        cfg.ollama_think=True
        self.assertNotEqual(model.identity,HTTPModel(cfg,transport).identity)
    def test_default_does_not_add_unsupported_control(self):
        cfg=Settings(model_backend='ollama',model='test');transport=Transport()
        HTTPModel(cfg,transport).generate([],{'type':'object'})
        self.assertNotIn('think',transport.payload)
    def test_invalid_type_or_backend_rejected(self):
        for cfg in [Settings(model_backend='ollama',ollama_think='false'),Settings(model_backend='openai_compatible',ollama_think=False)]:
            with self.assertRaises(ValueError):cfg.validate()


if __name__=='__main__':unittest.main()
