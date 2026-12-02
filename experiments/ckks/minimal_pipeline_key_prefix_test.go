package refresh

import (
	"errors"
	"fmt"
	"io"
	"path/filepath"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	pipelineCapMode     = "cap-one-p"
	pipelineBalancedCap = "cap-one-p-balanced"
	pipelineNativeCap   = "native-capped"
	pipelineMixedOneCap = "one-p-return-mixed-trace-capped"
)

var errCappedPipelineIdentity = errors.New("capped key changed ciphertext output")

func isCapComparison(mode string) bool {
	return mode == pipelineCapMode || mode == pipelineBalancedCap
}

func isNativePipeline(arm string) bool {
	return arm == pipelineNative || arm == pipelineNativeCap
}

func cappedPipeline(arm string) bool {
	return arm == pipelineNativeCap || arm == pipelineMixedOneCap
}

func prefixBasisID(levelQ int) string {
	return fmt.Sprintf("q-prefix-%02d-p0", levelQ+1)
}

func cappedPipelineKey(p ckks.Parameters, key pipelineKey) pipelineKey {
	if key.Kind != pipelineNativeKind && key.Kind != pipelineRelinKind {
		return key
	}
	capQ := maximumPipelineUseLevel(key.Consumes)
	if capQ == p.MaxLevel() {
		return key
	}
	key.ParentID = key.ID
	key.ID = fmt.Sprintf("%s-q%d", key.ID, capQ)
	key.Basis = prefixBasisID(capQ)
	key.Rows = capQ + 1
	key.Groups = key.Groups[:key.Rows]
	return key
}

func maximumPipelineUseLevel(uses []pipelineUse) int {
	level := -1
	for _, use := range uses {
		level = max(level, use.LevelQMax)
	}
	return level
}

// The issuer projects expanded, one-P, singleton native rows only. A fresh
// allocation owns precisely the retained rows and limbs. No view can keep
// discarded coefficients alive or be used to mutate the full parent.
func copyNativeKeyPrefix(t testing.TB, p ckks.Parameters, parent *rlwe.EvaluationKey, capQ int) *rlwe.EvaluationKey {
	t.Helper()
	if p.PCount() != 1 || capQ < 0 || capQ >= p.MaxLevel() {
		t.Fatal("unsupported native key prefix")
	}
	validateNativeMaterial(t, p, parent, p.MaxLevel(), p.QCount())
	child := rlwe.NewEvaluationKey(p, rlwe.EvaluationKeyParameters{LevelQ: &capQ})
	for i, row := range child.Value {
		for j := range row[0] {
			row[0][j].CopyLvl(capQ, 0, parent.Value[i][0][j])
		}
	}
	return child
}

// Full parents have already been issued. The extra read is part of the
// paired issuer, and no parent is read in a capped deployment worker.
func issuePipelineKeyPrefix(t testing.TB, dir string, p ckks.Parameters, child *pipelineKey, parent pipelineKey) {
	t.Helper()
	if child.ParentID != parent.ID || child.Galois != parent.Galois ||
		child.Kind != parent.Kind || parent.Basis != pipelineQAllP0 {
		t.Fatal("incompatible projection parent")
	}
	start := time.Now()
	var material io.WriterTo
	pipelineReadKey(t, dir, parent, func(r io.Reader) {
		capQ := child.Rows - 1
		switch parent.Kind {
		case pipelineNativeKind:
			g := new(rlwe.GaloisKey)
			pipelineReadObject(t, r, g)
			if g.GaloisElement != parent.Galois || g.NthRoot != p.RingQ().NthRoot() {
				t.Fatal("incorrect prefix parent Galois identity")
			}
			material = &rlwe.GaloisKey{GaloisElement: g.GaloisElement, NthRoot: g.NthRoot,
				EvaluationKey: *copyNativeKeyPrefix(t, p, &g.EvaluationKey, capQ)}
		case pipelineRelinKind:
			rlk := new(rlwe.RelinearizationKey)
			pipelineReadObject(t, r, rlk)
			material = &rlwe.RelinearizationKey{EvaluationKey: *copyNativeKeyPrefix(t, p, &rlk.EvaluationKey, capQ)}
		default:
			t.Fatal("unsupported prefix parent kind")
		}
	})
	child.ProjectionNS = time.Since(start).Nanoseconds()
	child.ParentSHA256 = parent.SHA256
	child.GenerationNS = parent.GenerationNS
	start = time.Now()
	child.SerializedBytes, child.SHA256 = pipelineWriteFile(t, filepath.Join(dir, child.ID+".bin"),
		func(w io.Writer) { pipelineWriteObject(t, w, material) })
	child.SerializeNS = time.Since(start).Nanoseconds()
}

func acceptCappedPipelineBlock(block pipelineBlock) error {
	manifests := make(map[string]pipelineManifest)
	workers := make(map[string]pipelineWorker)
	for i, m := range block.Manifests {
		manifests[m.Arm] = m
		workers[m.Arm] = block.Workers[i]
	}
	for _, pair := range [][2]string{{pipelineNative, pipelineNativeCap}, {pipelineMixedOne, pipelineMixedOneCap}} {
		full, capped := manifests[pair[0]], manifests[pair[1]]
		if len(full.Keys) != len(capped.Keys) {
			return fmt.Errorf("capped deployment changed key consumer closure")
		}
		parents := make(map[string]pipelineKey)
		for _, key := range full.Keys {
			parents[key.ID] = key
		}
		for _, key := range capped.Keys {
			if key.ParentID == "" {
				if !compatiblePipelineKey(key, parents[key.ID]) {
					return fmt.Errorf("unchanged key %s differs across prefix views", key.ID)
				}
			} else if parent, ok := parents[key.ParentID]; !ok || parent.SHA256 != key.ParentSHA256 ||
				parent.Kind != key.Kind || parent.Galois != key.Galois ||
				key.CoefficientBytes >= parent.CoefficientBytes || key.SHA256 == parent.SHA256 {
				return fmt.Errorf("capped key %s has a mismatched realized parent", key.ID)
			}
		}
		a, b := workers[pair[0]], workers[pair[1]]
		for i, sample := range a.Samples {
			for j, cycle := range sample.Cycles {
				if cycle.Output != b.Samples[i].Cycles[j].Output {
					return fmt.Errorf("%w: %s sample %d cycle %d", errCappedPipelineIdentity, capped.Arm, i, j+1)
				}
			}
		}
	}
	return nil
}

func TestNativeConsumerKeyPrefix(t *testing.T) {
	p := newPipelineProfile(t, 8, 5, false)
	m := makePipelineManifest(t, p, pipelineNativeCap, pipelineIndexed)
	idx := slices.IndexFunc(m.Keys, func(key pipelineKey) bool {
		return key.Kind == pipelineNativeKind && key.ParentID != ""
	})
	if idx < 0 {
		t.Fatal("fixture lacks a proper suffix-only cap")
	}
	declared := m.Keys[idx]
	params := p.one.BootstrappingParameters
	kgen := rlwe.NewKeyGenerator(params)
	sk := kgen.GenSecretKeyNew()
	full := kgen.GenGaloisKeyNew(declared.Galois, sk)
	capQ := declared.Rows - 1
	capped := &rlwe.GaloisKey{GaloisElement: full.GaloisElement, NthRoot: full.NthRoot,
		EvaluationKey: *copyNativeKeyPrefix(t, params, &full.EvaluationKey, capQ)}
	fullRLK := kgen.GenRelinearizationKeyNew(sk)
	relinLevel := p.plan.mod1.LevelQ
	cappedRLK := &rlwe.RelinearizationKey{EvaluationKey: *copyNativeKeyPrefix(t, params, &fullRLK.EvaluationKey, relinLevel)}
	fullKeys := rlwe.NewMemEvaluationKeySet(fullRLK, full)
	cappedKeys := rlwe.NewMemEvaluationKeySet(cappedRLK, capped)
	if err := p.plan.validateNativeGalois(cappedKeys, full.GaloisElement, capQ); err != nil {
		t.Fatal(err)
	}
	if err := p.plan.validateNativeGalois(cappedKeys, full.GaloisElement, capQ+1); err == nil {
		t.Fatal("accepted a caller beyond the capped Galois key")
	}
	if err := p.plan.validateNativeKey(&cappedRLK.EvaluationKey, relinLevel+1); err == nil {
		t.Fatal("accepted a caller beyond the capped relinearization key")
	}
	retained := &capped.Value[0][0][0].Q.Coeffs[0][0]
	*retained ^= 1
	if *retained == full.Value[0][0][0].Q.Coeffs[0][0] {
		t.Fatal("capped coefficient aliases parent")
	}
	*retained ^= 1

	native, projected := ckks.NewEvaluator(params, fullKeys), ckks.NewEvaluator(params, cappedKeys)
	encoder := ckks.NewEncoder(params)
	encryptor := rlwe.NewEncryptor(params, sk)
	for level := 0; level <= max(capQ, relinLevel); level++ {
		pt := ckks.NewPlaintext(params, level)
		pt.LogDimensions.Cols = p.logSlots
		if err := encoder.Encode(pipelineFixture(p.logSlots, 2000+level), pt); err != nil {
			t.Fatal(err)
		}
		ct, err := encryptor.EncryptNew(pt)
		ct = must(t, ct, err)
		if level <= relinLevel {
			a, err := native.MulRelinNew(ct, ct)
			a = must(t, a, err)
			b, err := projected.MulRelinNew(ct, ct)
			b = must(t, b, err)
			if !a.Equal(b) {
				t.Fatalf("relinearized square changed at Q level %d", level)
			}
		}
		if level > capQ {
			continue
		}
		a, b := ckks.NewCiphertext(params, 1, level), ckks.NewCiphertext(params, 1, level)
		if err := native.Automorphism(ct, full.GaloisElement, a); err != nil {
			t.Fatal(err)
		}
		if err := projected.Automorphism(ct, full.GaloisElement, b); err != nil {
			t.Fatal(err)
		}
		if !a.Equal(b) {
			t.Fatalf("direct native switch changed at Q level %d", level)
		}
		pool := rlwe.NewPool(params.RingQP()).AtLevel(level, 0)
		digits := pool.GetBuffDecompQP(*params.GetRLWEParameters(), level, 0)
		native.DecomposeNTT(level, 0, 1, ct.Value[1], ct.IsNTT, digits)
		if err := native.AutomorphismHoisted(level, ct, digits, full.GaloisElement, a); err != nil {
			t.Fatal(err)
		}
		if err := projected.AutomorphismHoisted(level, ct, digits, full.GaloisElement, b); err != nil {
			t.Fatal(err)
		}
		if !a.Equal(b) {
			t.Fatalf("hoisted native switch changed at Q level %d", level)
		}
		pool.RecycleBuffDecompQP(digits)
	}
	t.Logf("Galois %d matched direct and hoisted switches through Q%d; relinearized squares matched through Q%d", full.GaloisElement, capQ, relinLevel)
}
