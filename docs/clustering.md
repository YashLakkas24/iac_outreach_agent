# District clustering decision

**Model version:** `district_education_kmeans_v1`  
**Status:** selected candidate for the current 501-district feature matrix  
**Purpose:** create relative district-level education-need personas for geographic outreach planning.

## Selected model

- Algorithm: KMeans
- Features: `literacy_need`, `schooling_need`
- Number of clusters: `k=2`
- Initialization: `k-means++`
- `random_state`: `42`
- `n_init`: `20`
- Algorithm variant: `lloyd`

The two clustering features are min-max-scaled district-level NFHS-5 indicators. Both are oriented so larger values mean greater measured need.

## Model selection evidence

The exploratory evaluation compared k=2 through k=8 for the `district_education_only` feature set. It also evaluated all-four-feature and two-domain alternatives. State-level PLFS indicators were not selected as district-level clustering features because they are only observed at state geography.

| k | Silhouette | Davies–Bouldin | Calinski–Harabasz | Smallest cluster | Largest cluster | Max dominant-state share |
|---:|---:|---:|---:|---:|---:|---:|
| 2 | **0.4873** | **0.7208** | 699.3350 | 206 | 295 | 16.02% |
| 3 | 0.4323 | 0.7698 | **709.0301** | 102 | 232 | 20.59% |
| 4 | 0.3920 | 0.8075 | 681.8764 | 68 | 203 | 36.76% |
| 5 | 0.3967 | 0.8257 | 690.4249 | 68 | 134 | 36.76% |
| 6 | 0.3909 | 0.7856 | 696.6488 | 37 | 129 | 36.76% |
| 7 | 0.3744 | 0.8532 | 688.3774 | 34 | 95 | 38.24% |
| 8 | 0.3716 | 0.8319 | 681.5194 | 29 | 93 | 37.93% |

### Why k=2 was selected

k=2 had the highest silhouette score and lowest Davies–Bouldin score among the tested candidates. Its cluster sizes (206 and 295) are reasonably balanced, and both clusters span 14 or more states. The maximum dominant-state share was about 16.0%.

k=3 had a slightly higher Calinski–Harabasz score, but its silhouette and Davies–Bouldin results were weaker. The additional cluster also produced a smaller 102-district group. For k=4 through k=8, separation weakened and state concentration generally increased.

A separate 30-seed sensitivity check reported:
- k=2: mean ARI 1.0000 and minimum ARI 1.0000.
- k=3: mean ARI 0.9671 and minimum ARI 0.9156.

Therefore, k=2 is retained as the simpler and more stable baseline. This is a documented deviation from a requested candidate range beginning at k=3: k=3–8 were evaluated, but k=2 was retained after including the two-cluster baseline in the comparison.

## Persona interpretation

The raw integer `cluster_id` is an arbitrary KMeans label and must not determine the persona name.

The implementation orders cluster centroids using their mean across `literacy_need` and `schooling_need`:
- Lower centroid: **Lower Relative Women's Education-Need Proxy**
- Higher centroid: **Higher Relative Women's Education-Need Proxy**

The mapping is recalculated from centroid values every run. Do not hardcode that cluster 0 or cluster 1 is the higher-need persona.

These are relative district profiles, not individual-level assessments, eligibility decisions, or proof of causality.
## MVP channel assignment

The preferred channel is assigned independently of the KMeans model.

According to `docs/PRD.md`, Section 3.4, WhatsApp is the preferred
first channel for the MVP.

Therefore, all district personas receive:

- Preferred channel: `whatsapp`

This is a global MVP operational default. It is not inferred from
education indicators, cluster membership, or district characteristics.

It must not be interpreted as an individual candidate's channel
preference or permission to receive messages.

The actual communication channel is recorded on
`campaigns.channel`. Before dispatch, the system must check the
candidate's latest consent record for the selected channel and purpose.
A revoked consent must block the send.

Channel configuration is maintained in `config/channel_policy.yaml`.
## Geographic limitations

- KMeans uses only the two district-level NFHS-5 education features.
- The features measure women's education for ages 15–49. They are proxies and do not directly measure the education level of all young people.
- Youth unemployment and worker population ratio from PLFS remain state-level context. They are not used to determine district cluster membership.
- With education-only clustering and k=2, segmentation effectively separates districts into lower-education-need and higher-education-need groups. The PLFS youth unemployment and worker population ratio features affect the impact score only; they do not affect cluster assignment.
- Districts in the same state share the two state-level labour-market values in the scoring output, but that does not make those values district observations.

## Reproduction

From the repository root, after generating the feature matrix and canonical impact scores:

```bash
python -m etl.build_district_feature_matrix
python -m targeting.score
python -m etl.build_district_segments
```

The clustering logic is centralized in `targeting/cluster.py`; the ETL builder remains responsible for loading inputs, attaching the canonical impact score, validating provenance, and writing the output artifacts. It does not write to PostgreSQL.

The selected model settings and the selection evidence are also stored in the segmentation metadata.
