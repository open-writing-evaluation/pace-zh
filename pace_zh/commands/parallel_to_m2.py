import argparse
from contextlib import ExitStack
# import errant
import pace_zh
import stanza

def main():
    # Parse command line args
    args = parse_args()
    if args.lang == "zh" and (args.lev or args.merge != "rules"):     # checked before the models load
        raise SystemExit("-lang zh: edits are cut by the Chinese rules; -lev and -merge are not available")
    print("Loading resources...")
    # Load Errant
    # annotator = errant.load(args.lang)
    annotator = pace_zh.load(args.lang)
    if args.lang == "zh":
        # Chinese: write layers 1 to args.layers (edits, generic labels, grammar layer, syllabus layer)
        from pace_zh.zh import classifier
        from pace_zh.zh.written import mostly_other_script
        classifier.LAYERS = args.layers
    n_other = 0


    print("Processing parallel files...")
    # Process an arbitrary number of files line by line simultaneously. Python 3.3+
    # See https://tinyurl.com/y4cj4gth . Also opens the output m2 file.
    with ExitStack() as stack, open(args.out, "w", encoding="utf-8") as out_m2:
        in_files = [stack.enter_context(open(i, encoding="utf-8")) for i in [args.orig]+args.cor]
        # Process each line of all input files        
        for line in zip(*in_files):
            # Get the original and all the corrected texts
            orig = line[0]
            cors = line[1:]
            
            # If corrected texts in TSV format (separated by tab character) -> split the references
            cors_combined = []
            for cor_item in cors:
                cors_combined.extend(cor_item.split("\t"))
            cors = cors_combined    
                
            # Skip the line if orig is empty
            if not orig.strip(): continue
            if args.lang == "zh" and mostly_other_script(orig):
                n_other += 1
            # Parse orig with Stanza
            orig = annotator.parse(orig.strip())
            # Parse the corrected texts that differ from orig (None marks a noop)
            cors = [None if orig.text.replace(" ", "").strip() == cor.replace(" ", "").strip()
                    else annotator.parse(cor.strip()) for cor in cors]
            # Let the language module re-parse orig and the corrections in view of each other
            orig, parsed = annotator.prepare(orig, [cor for cor in cors if cor is not None])
            parsed = iter(parsed)
            cors = [None if cor is None else next(parsed) for cor in cors]
            # Write orig to the output m2 file
            # Putting spaces between words
            s_text = " ".join([token.text 
                               for token in orig.iter_words()
                              ])
            out_m2.write("S " + s_text +"\n")
            # out_m2.write("S " + orig.text +"\n")
            # Loop through the corrected texts
            for cor_id, cor in enumerate(cors):
                # If the texts are the same, write a noop edit
                if cor is None:
                    out_m2.write(noop_edit(cor_id)+"\n")
                # Otherwise, do extra processing
                else:
                    # Align the texts and extract and classify the edits
                    edits = annotator.annotate(orig, cor, args.lev, args.merge)
                    # Loop through the edits
                    for edit in edits:
                        # Write the edit to the output m2 file
                        out_m2.write(edit.to_m2(cor_id)+"\n")
            # Write a newline when we have processed all corrections for each line
            out_m2.write("\n")
    if n_other:
        print(f"Warning: {n_other} learner sentences are mostly in traditional or Japanese characters. "
              "The dictionary holds simplified forms only, so they are divided and labelled less reliably.")

# Parse command line args
def parse_args():
    parser=argparse.ArgumentParser(
        description="Align parallel text files and extract and classify the edits.\n",
        formatter_class=argparse.RawTextHelpFormatter,
        usage="%(prog)s [-h] [options] -orig ORIG -cor COR [COR ...] [-tsv yes] -out OUT")
    parser.add_argument(
        "-orig",
        help="The path to the original text file.",
        required=True)
    parser.add_argument(
        "-cor",
        help="The paths to >= 1 corrected text files.",
        nargs="+",
        default=[],
        required=True)
    parser.add_argument(
        "-out", 
        help="The output filepath.",
        required=True)
    parser.add_argument(
        "-lang",
        # help="The 3-letter language code (default: eng).",
        # default="eng")
        help="The 2-letter language code (default: en).",
        default="en")
    parser.add_argument(
        "-layers",
        help="Chinese only: write layers 1 to N. 1: the edits; 2: adds the generic labels;\n"
             "3: adds the grammar layer (CLASS, CODE); 4: adds the syllabus layer (points and levels). Default: 4.",
        type=int,
        choices=[1, 2, 3, 4],
        default=4)
    parser.add_argument(
        "-lev",
        help="Align using standard Levenshtein (default: True).",
        action="store_true")
    parser.add_argument(
        "-merge",
        help="Choose a merging strategy for automatic alignment.\n"
            "rules: Use a rule-based merging strategy (default)\n"
            "all-split: Merge nothing: MSSDI -> M, S, S, D, I\n"
            "all-merge: Merge adjacent non-matches: MSSDI -> M, SSDI\n"
            "all-equal: Merge adjacent same-type non-matches: MSSDI -> M, SS, D, I",
        choices=["rules", "all-split", "all-merge", "all-equal"],
        default="rules")
    args=parser.parse_args()
    return args

# Input: A coder id
# Output: A noop edit; i.e. text contains no edits
def noop_edit(id=0):
    return "A -1 -1|||noop|||-NONE-|||REQUIRED|||-NONE-|||"+str(id)

# test use only
if __name__=="__main__":
    main()