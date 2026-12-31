import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import pandas as pd
from demo import synthetic,example
from neurosage import predictions,read_dev,attach_features,ReliabilityLayer
from neurosage.adapter import P,D,Y,MODEL,CUTS,map_dev_features
from neurosage.framework import MODES

class TestLayer(unittest.TestCase):
    def test_original_decisions(self):
        q = predictions("Q",dict(AD=.44,VD=.26,LBD=.27))
        self.assertEqual(q[D].values.tolist(),[[1,0,1]])
        layer,_ = example("confidence")
        r = layer.assess(q)
        np.testing.assert_allclose(r.confidence,[.44,.74,.27])
        self.assertEqual(r.pred.tolist(),[1,0,1])

    def test_modes_and_batch(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                layer,q = example(mode)
                one = layer.assess(q.iloc[[0]])
                many = layer.assess(q.iloc[::-1])
                pd.testing.assert_frame_equal(one,many[many.case_id==q.index[0]].reset_index(drop=True),
                                              atol=1e-10,rtol=1e-10)
                self.assertEqual(len(one),3)
                self.assertTrue(one.error_score.between(0,1).all())

    def test_schema(self):
        layer,q = example()
        for change in (q.assign(y_AD=0),q.assign(fold=2),q.assign(p_VD=1.2),
                       q.assign(pred_AD=np.nan),q.drop(columns=["clinical__c0"]),pd.concat([q,q])):
            with self.assertRaises(ValueError):
                layer.assess(change)

    def test_roles(self):
        x,y = synthetic()
        with self.assertRaises(ValueError):
            ReliabilityLayer("full").fit(x[:160],y[:160],reference=(x[159:320],y[159:320]))
        with self.assertRaises(ValueError):
            ReliabilityLayer("full").fit(x[:160],y[:160])
        m = ReliabilityLayer().fit(x[:160],y[:160])
        with self.assertRaises(ValueError):
            m.set_policy(x[159:300])
        m.set_policy(x[160:300])
        with self.assertRaises(ValueError):
            m.set_policy(x[300:])
        with self.assertRaises(ValueError):
            m.assess(x[250:310])
        with self.assertRaises(ValueError):
            m.assess(x[:1])

    def test_missing_block(self):
        m,q = example()
        q = q.iloc[[0]].copy()
        q.loc[:,q.columns.str.startswith("morph__")] = np.nan
        out = m.assess(q)
        self.assertEqual(out.action.tolist(),["DEFER"]*3)
        self.assertTrue(out.error_score.isna().all())

    def test_join_order(self):
        x,_ = synthetic()
        feat = x.drop(columns=P+D)
        self.assertTrue(x.equals(attach_features(x[P+D],feat.iloc[::-1])))
        with self.assertRaises(ValueError):
            attach_features(x[P+D],feat.iloc[1:])

    def test_reference_and_pca(self):
        x,y = synthetic()
        z = np.random.default_rng(8).normal(size=(len(x),34))
        for j in range(34):
            x[f"t1__{j}"] = z[:,j]
        x.loc[x.index[3],"clinical__c0"] = np.nan
        m = ReliabilityLayer("full").fit(x[160:330],y[160:330],reference=(x[:160],y[:160]))
        self.assertEqual(m.bank.z.shape,(160,36))
        m.set_policy(x[330:410])
        a = m.assess(x[410:])
        self.assertTrue(a.support_distance.ge(0).all())
        self.assertTrue(a.local_error.between(0,1).all())

    def test_ties(self):
        x,y = synthetic()
        m = ReliabilityLayer("confidence").fit(x[:100],y[:100])
        pol = x[100:120].copy()
        pol[P+D] = np.repeat(x[P+D].values[0:1],20,axis=0)
        m.set_policy(pol)
        self.assertEqual(list(m.policy_coverage.values()),[1.]*3)

    def test_export_mapping(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            df = pd.DataFrame({"case_id":[f"D{i+1:04d}" for i in range(336)],
                               "fold":np.arange(336)%5})
            rng = np.random.default_rng(1)
            df[P] = rng.random((336,3))
            df[D] = (df[P].values>=CUTS).astype(int)
            df[Y] = (np.arange(336)[:,None] < [217,112,73]).astype(int)
            file = root/"dev_oof.csv"
            df.iloc[::-1].to_csv(file,index=False)
            x,y,f = read_dev(file)
            ids = [f"dummy{i}" for i in range(336)]
            archive = root/"fake.npz"
            np.savez(archive,dev_ids=ids,folds=df.fold.values,y_dev=df[Y].values,
                     **{"oof__"+MODEL:df[P].values})
            features = pd.DataFrame({"clinical__n":np.arange(336)},index=pd.Index(ids,name="NACCID"))
            joined = map_dev_features(archive,x,y,f,features.sample(frac=1,random_state=6))
            self.assertEqual(joined.loc["D0070","clinical__n"],69)
            x.loc["D0001","p_AD"]=.123
            with self.assertRaises(ValueError):
                map_dev_features(archive,x,y,f,features)
            df.iloc[:84].to_csv(file,index=False)
            with self.assertRaises(ValueError):
                read_dev(file)
            df.loc[0,"pred_AD"] = 1-df.loc[0,"pred_AD"]
            df.to_csv(file,index=False)
            with self.assertRaises(ValueError):
                read_dev(file)

if __name__=="__main__":
    unittest.main()
