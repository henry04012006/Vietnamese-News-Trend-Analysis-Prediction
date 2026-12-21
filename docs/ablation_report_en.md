# Report insert — Branch B gate ablation

Target: `reports/final_report/main.tex`. **Add** the method to V.3 (“Comparison and lifecycle representation”). **Add** the table and discussion to VI.5 immediately after sensitivity and before the paragraph beginning “We also summarize episode onsets by quarter.” **Replace nothing** in V.3 or VI.5. The text in VI.6 about the original empty review sheet describes the frozen run; coordinate any VI.6 replacement separately with Person 1. The shared TeX file was not edited.

## V.3 — Add: Ablation design

We evaluated six one-component ablations of the retrospective event detector on the same Phase 4 panels, event assignments, coverage mask, baselines, and thresholds. Each gate ablation omitted exactly one requirement from the burst-day decision: Poisson surprise, Kleinberg burst state, lift, daily corpus share, or cumulative outlet count. Valid coverage and the minimum daily article count remained mandatory. We retained the episode ranking formula (sum of positive Kleinberg gains over the episode, with maximum Poisson surprise as a secondary key). Thus the Kleinberg ablation removes a gate, not the algorithm or its contribution to ranking. The segmentation ablation joined only burst days that were consecutive in calendar time; unlike setting the original valid-gap budget to zero, it also prevented bridging masked dates. The term detector was unchanged, so corroboration always used the same term episodes. Robust Z-score was diagnostic and was not ablated.

We prespecified episode cutoffs of 25, 50, and 100 and a separate event cutoff of 100. Episode membership was compared by event ID and exact onset and end dates. To distinguish boundary changes, splits, and merges, we linked intervals only when they belonged to the same event and shared a calendar day; connected components determined the change type. Phase 7 judgments were transferred only when episode identity and review evidence could be verified against the original sample and its catalog snapshot.

## VI.5 — Add: Results after sensitivity

| Omitted component | Events | Event-days | Episodes | Exact Top-100 episode overlap | Jaccard | Reviewed Top-100 |
|---|---:|---:|---:|---:|---:|---:|
| None (full) | 987 | 1,229 | 1,079 | 100 | 1.000 | 98/100 |
| Poisson gate | 1,811 | 2,652 | 1,995 | 64 | 0.471 | 63/100 |
| Kleinberg state gate | 990 | 1,232 | 1,082 | 100 | 1.000 | 98/100 |
| Lift gate | 987 | 1,234 | 1,080 | 96 | 0.923 | 94/100 |
| Corpus share gate | 987 | 1,229 | 1,079 | 100 | 1.000 | 98/100 |
| Multisource gate | 1,094 | 1,353 | 1,193 | 96 | 0.923 | 94/100 |
| Gap bridging | 987 | 1,229 | 1,103 | 82 | 0.695 | 80/100 |

*Suggested caption: Branch B detector ablation on fixed inputs. An event-day is a detected event–date pair. Overlap counts shared episode identities with the full ranking; “reviewed” counts usable judgments, not positive judgments.*

Removing the Poisson gate produced the largest change in both episode yield and Top-100 membership. It extended or merged some existing episodes; for example, two episodes of E196050 (15 December and 18–19 December 2025) became one interval spanning 15–19 December. Disabling bridging preserved burst-day decisions but split 23 episode groups. Removing the share gate made no difference on this snapshot, which does not establish redundancy on a different corpus or under other thresholds. The proportion of corroborated episodes decreased from 64.78% in the full detector to 52.93% without the Poisson gate; this is an internal agreement signal, not an accuracy measure.

No variant had complete human labels at any prespecified cutoff. The full detector had 81 positive judgments among 98 usable Top-100 reviews (82.65% on the labeled subset, not Precision@100). Reviewed subsets differ between variants and favor the original sampling design; their rates do not establish a quality advantage. We exported 64 distinct unresolved or previously unreviewed Top-100 episodes for blinded review. The experiment describes retrospective detection on fixed inputs and does not evaluate future forecasting.

### VI.5 — Add after the ablation table: measured causes

At α = 0.001 (surprise threshold 3), 1,423 valid event-days failed only the Poisson gate. All 765,632 valid event-days below the volume-share floor also failed Poisson, so removing the share gate alone admitted none on this snapshot. All five gate ablations preserved every original burst day. Dropping Poisson created 926 wholly new episode groups, expanded 185 intervals and merged 10 groups. With bridging disabled, 24 valid quiet gaps split 23 groups; the burst-day set was unchanged. Of the 36 full Top-100 episode identities that left that list without Poisson, 21 changed boundaries and 15 retained their identity but fell below rank 100. All 15 events that left the separate event Top-100 remained in the catalog. The score sums positive Kleinberg gains across the valid days of an episode, not only its flagged burst days; segmentation can therefore change ranking even when the detected days are unchanged. These findings describe the original run; they do not establish detector accuracy or generalize to a different parameter setting.