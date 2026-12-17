from importlib import import_module
import json
import stanza
from pace_zh.annotator import Annotator

# ERRANT version
__version__ = '3.0.1'

# Load an ERRANT Annotator object for a given language
def load(lang, nlp=None, legacy=True, use_gpu=True):
    # Make sure the language is supported
    if legacy:
        supported = {"en", "ko", "zh", "de", "uk", "cs"}
        if lang not in supported:
            raise ValueError(f"{lang} is an unsupported or unknown language")

        # Load Stanza pipeline
        if lang=="en":
            nlp = nlp or stanza.Pipeline(lang, processors="tokenize,pos,mwt,lemma,depparse") # optimize for faster performace
        elif lang in ["de", "uk", "cs"]:
            nlp = nlp or stanza.Pipeline(lang, processors="tokenize,pos,mwt,lemma,depparse") 
        elif lang=="zh":
            SAVED_MODEL_FOLDER = "./trained_models/"  # point to the folder with save pt files
            # Define paths for all custom models
            tokenize_path = SAVED_MODEL_FOLDER + "UD_Chinese-GSDSimpLTP_model/saved_models/tokenize/zh_gsdsimpltp_tokenizer.pt"
            pos_path = SAVED_MODEL_FOLDER + "UD_Chinese-GSDSimpLTP_model/saved_models/pos/zh_gsdsimpltp_nocharlm_tagger.pt"
            lemma_path = SAVED_MODEL_FOLDER + "UD_Chinese-GSDSimpLTP_model/saved_models/lemma/zh_gsdsimpltp_nocharlm_lemmatizer.pt"
            
            # Stanza, or another tool given as nlp (pace_zh/zh/parsers.py). The same object also
            # tags given words: both sentences are tagged again after they have been given one
            # word division (pace_zh/zh/words.py)
            if nlp is None:
                from pace_zh.zh.parsers import StanzaParser    # Stanza, models in parsers.py
                nlp = StanzaParser()
            nlp_pretokenized = nlp

            #nlp = nlp or stanza.Pipeline(lang, processors="tokenize,pos,lemma,depparse") # optimize for faster performace
        else:
            nlp = nlp or stanza.Pipeline(lang) 
            

        
        # Load language edit merger
        merger = import_module(f"pace_zh.{lang}.merger")
        if lang == "zh":
            merger.nlp_pretokenized = nlp_pretokenized

        # Load language edit classifier
        classifier = import_module(f"pace_zh.{lang}.classifier")
        classifier.nlp = nlp
    else:
        with open("pace_zh/stanza_resources_1.7.0.json", mode='r', encoding='utf-8') as f:
            stanza_supported = json.load(f).keys()
        
        if lang not in stanza_supported:
            raise ValueError(f"{lang} is an unsupported or unknown language")
        
        if lang=="en":
            nlp = nlp or stanza.Pipeline(lang, processors="tokenize,pos,mwt,lemma,depparse") # optimize for faster performace
        elif lang=="zh":
            nlp = nlp or stanza.Pipeline(lang, processors="tokenize,pos,lemma,depparse") # optimize for faster performace
        else:
            nlp = nlp or stanza.Pipeline(lang) 

        merger = import_module(f"pace_zh.multi.merger")
        classifier = import_module(f"pace_zh.multi.classifier")
        classifier.nlp = nlp

    # Return a configured ERRANT annotator
    return Annotator(lang, nlp, merger, classifier)
