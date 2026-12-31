"""Build one predictions-only DEV layer and send it ONE invented query.
This is a wiring check only. It does not measure or report performance.
"""
import argparse
from neurosage import predictions, ReliabilityLayer, read_dev

def make_layer(path):
    x,y,folds = read_dev(path)
    # Demonstration roles only. Keep fold 4 unused. No access to test arrays.
    learn = folds.isin([0,1,2])
    policy = folds.eq(3)
    layer = ReliabilityLayer("context")
    layer.fit(x.loc[learn], y.loc[learn])
    return layer.set_policy(x.loc[policy], coverage=.8)

if __name__=="__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv")
    args = ap.parse_args()
    layer = make_layer(args.csv)
    query = predictions("invented", {"AD":.82, "VD":.28, "LBD":.27})
    print("DEV wiring only | invented query | no clinical interpretation")
    print(layer.assess(query).drop(columns=["case_id"]).round(3).to_string(index=False))
    print("No evaluation. No files saved. Provenance of base predictions still needs audit.")
