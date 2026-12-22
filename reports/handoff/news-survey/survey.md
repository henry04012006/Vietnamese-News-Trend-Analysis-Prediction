# Detecting bursts in Vietnamese news

## 1 Introduction

Between 31 May and 2 June 2026, three Vietnamese newspapers published 87 articles about an entrance examination in Ho Chi Minh City. Coverage peaked on 1 June. That total leaves two questions open. How much attention did the examination receive relative to other news on those dates? Did the articles describe the same examination, or did the newspapers cover several admissions stories at once?

These questions arise whenever the size and composition of a news stream change. The median number of articles collected per day in our corpus rose from 208 in 2023 to 669 in 2026. At those volumes, ten articles would account for 4.8% and 1.5% of the daily total, respectively. A fixed count threshold would treat the two observations alike. A collection outage creates a different problem. If an outlet disappears from the archive for several days, the resumption of ordinary reporting can resemble a sudden increase in interest.

We examine 463,995 cleaned articles from *Thanh Niên*, *Tuổi Trẻ* and *VietnamNet*, dated 1 January 2023 to 7 November 2026. We combine the historical VietOnlineNews collection [\[1\]](https://huggingface.co/datasets/VLUS06/VietOnlineNews) with a 2026 crawl of the same outlets. The unit of interest is an *event*, a specific incident reported in one or more articles. A *trend episode* is an interval of unusually intense coverage of that incident. An event may give rise to several episodes. Our measure of attention is the share of reporting devoted to an event within the monitored newspapers. It cannot establish how many readers followed the story.

Research on news clustering [\[3\]](https://aclanthology.org/D18-1483.pdf) and term bursts [\[6\]](https://www.vldb.org/conf/2005/papers/p181-fung.pdf) offers two ways to follow coverage across publishers. One follows articles about an incident. The other follows words that recur across stories. We use both to address three questions.

**RQ1. Event identity.** How reliably can articles from different outlets be assigned to a common incident when headlines, named entities and publication times vary?

**RQ2. Burst detection.** Which incidents attract unusually high coverage relative to their recent history and the size of the daily news stream? How often do associated names and phrases show a contemporaneous increase?

**RQ3. Interpretation.** Which patterns of growth and decline recur around the peak, and how often do reviewers judge the highest-ranked episodes to be coherent news events?

We trace each statistical signal back to the articles that produced it. The analysis concerns historical episodes and the timing of alerts within them. Forecasting future publication volume remains a separate task.

## 2 Literature Research

### 2.1 From event mentions to cross-outlet incidents

An incident may be described without a stable name. An initial headline may identify a district, a later report may name an official, and a third may describe the consequences. Conversely, two articles can mention the same official while reporting unrelated decisions. The distinction between locating an event mention and identifying a common incident determines which training data and evaluation measures are appropriate.

**Vietnamese event extraction.** Nguyen et al. [\[2\]](https://aclanthology.org/2024.lrec-main.217.pdf) annotated 1,066 documents from Báo Mới for the BKEE benchmark. Their experiments separate entity mentions, event triggers and arguments. With PhoBERT, OneIE achieved an event detection F1 of 62.8% and an argument extraction F1 of 53.0%. The authors document errors in word segmentation and span boundaries. For our lexical branch, these errors matter because variants of the same name can divide its frequency across several series. BKEE provides evidence about extraction quality. Establishing whether articles refer to a single incident requires a separate set of cross-document labels.

**Grouping incoming articles.** Miranda et al. [\[3\]](https://aclanthology.org/D18-1483.pdf) ranked candidate clusters using lexical, entity and temporal evidence. In the English evaluation set of 8,726 articles, adding timestamps raised pairwise F1 from 92.7% to 94.1%. Precision rose from 92.9% to 98.2%, while recall fell from 92.5% to 90.3%. Temporal proximity helped rule out unrelated articles, at the cost of missing some true links. A similar trade-off is plausible in our system, where an event can accept new articles for up to 14 days and must have seen activity within the preceding three days.

Saravanakumar et al. [\[4\]](https://aclanthology.org/2021.eacl-main.198.pdf) combined sparse term weights, time and contextual embeddings trained to represent event similarity with explicit entity information. On the English benchmark, the authors reported B³ F1 of 94.76% for their model and 92.36% for the Miranda system under the same scoring rule. Their analysis of fragmented clusters is particularly relevant here. Dividing one incident across several clusters can leave every fragment below a burst threshold even when their combined coverage is exceptional. The 94.1% reported in the earlier paper counts pairs, whereas B³ gives each article equal weight. Directly subtracting these headline scores would obscure the effect of the scoring rule.

**Discovery without event labels.** Yoon et al. [\[5\]](https://arxiv.org/pdf/2304.04099) used thematic keywords and recency to weight sentences and update story representations in sliding windows. On WCEP19, their USTORY model with a RoBERTa sentence encoder achieved a mean B³ F1 of 0.825, compared with 0.790 when thematic weighting was removed. The benchmark retained stories with at least 50 articles. In our corpus, 272,131 of 320,056 event clusters contain a single non-routine article. A method evaluated on large stories may behave differently when a second report is the only evidence linking two outlets.

### 2.2 Detecting bursts in a changing news stream

A cluster answers a question about identity. To determine when that incident became prominent, a detector also needs a reference level of activity. A long-running issue can attract many articles on an ordinary day. A much smaller number of reports may be exceptional for a newly emerging incident. The choice of what to count and how to estimate its expected frequency therefore shapes the set of events that a detector can recover.

**From words to events.** Fung et al. [\[6\]](https://www.vldb.org/conf/2005/papers/p181-fung.pdf) began with individual features in 66,300 *South China Morning Post* articles published in 2003 and 2004. They estimated how likely each term count was under a background model and then grouped terms using evidence from shared documents. Of 93,807 features, 373 exhibited bursts and the algorithm identified 28 events. The authors illustrate why overlapping peaks alone are insufficient. Reports about SARS and Iraq rose at similar times, yet the terms occurred together far less consistently than *SARS* and *outbreak*. A shared calendar can connect unrelated stories.

This distinction motivates the two branches in the Vietnamese study. Branch A tracks named entities and salient headline phrases across articles. Branch B counts articles assigned to each incident. The lexical series can preserve a signal when a single incident has been split across clusters. It can also combine distinct incidents involving the same institution. We therefore require an article link between the event and the term, and allow the term burst to overlap the event interval or fall within one day of it. A reviewer can then inspect the supporting articles.

**From isolated counts to intervals.** Kleinberg [\[7\]](https://www.cs.cornell.edu/home/kleinber/bhs.pdf) modeled bursts as transitions to states with higher rates of activity. A penalty for entering a higher state discourages frequent switches driven by isolated fluctuations. In the batched formulation, the model accounts for the number of relevant documents within each batch. In a separate experiment on email, the total burst weight was 369,980 for the observed sequence and averaged 25,141 over 100 random permutations. The experiment tests whether temporal ordering carries information. It leaves open the substantive meaning of any individual burst.

Our detector estimates the expected count from the preceding 14 calendar days, using valid observations and adjusting for the current volume of news. A Poisson tail score measures how surprising the observed count is, while a two-state adaptation of Kleinberg’s model identifies elevated activity. We also require a minimum share of coverage and support from multiple outlets. Recurring bulletins are filtered before estimation, and unreliable dates are distinguished from observed days with no coverage.

**Detection time.** The distinction between an alert and a historical episode also affects interpretation. Among the 1,079 episodes identified retrospectively, the forward filter first qualified 102 before the peak and 977 on the peak day. This comparison conditions on inclusion in the historical catalog. A prospective test would also need to log alerts outside that catalog and build the vocabulary and coverage checks using only information available at the time.

### 2.3 Validating clusters and ranked trend episodes

Evaluation depends on the decision being judged. An article can be assigned to the correct incident even if the coverage remains routine. Conversely, a group of reports may show a sharp increase because unrelated incidents were merged. We therefore distinguish the quality of article assignments, the credibility of detected episodes and the consistency of human judgments.

**Article assignments.** Amigó et al. [\[8\]](https://link.springer.com/content/pdf/10.1007/s10791-008-9066-8.pdf) compared clustering measures against four formal criteria and tested the underlying preferences with eight assessors. B³ was the only measure they examined that satisfied all four criteria for ordinary, non-overlapping partitions. It evaluates the cluster around each item. Pairwise F1 counts links between articles, so an incident containing ten articles contributes 45 positive pairs while a singleton contributes none. The distinction helps explain why the same partition can receive quite different scores.

In our audit of 1,356 articles, B³ F1 was 0.9330 and pairwise F1 was 0.6347. Pairwise recall (0.6013) fell below precision (0.6721), indicating missed links between articles about the same incident. The two sampled dates provide a limited test of the recorded assignments. They cannot establish how consistently the system links reports across an entire news cycle.

**Judging detected episodes.** The definition of relevance can change the apparent reliability of an evaluation. Feys et al. [\[9\]](https://users.ugent.be/~cdvelder/papers/2014/feys2014fire.pdf) found that the overlap between two assessors’ sets of relevant Flemish news articles rose from 0.47 to 0.71 on the Jaccard scale when weakly related articles were admitted alongside strongly related ones. The decision boundary matters for a news burst as well. A passing reference to an examination carries less evidence of an admissions story than a report devoted to its results.

Guille and Favre [\[10\]](https://arxiv.org/pdf/1505.05657) required two judges to accept a candidate and recorded duplicate descriptions separately. Among the top 40 detections per Twitter corpus, their MABED method attained precision of 0.775 in English and 0.825 in French. Di Crescenzo et al. [\[11\]](https://fgullo.github.io/files/papers/WIMS17.pdf) instead collected three judgments per candidate in HERMEVENT. About 75% of 780 stories matched real events under majority voting. These rates depend on the evidence shown to reviewers and the decision rule.

**Evidence from the two branches.** Both branches draw on the same articles. In our study, the lexical branch corroborated all 25 highest-ranked event episodes, yet reviewers confirmed 22 of them (88%, 95% Wilson interval 70.04% to 95.83%). Agreement can guide inspection, but it cannot substitute for that inspection. Precision among selected alerts also leaves the number of missed events unknown.

The review design assigns a second reader to 32 of 160 episodes. At the reporting cutoff, the two readers agreed on 12 of 13 completed pairs (Cohen’s κ = 0.6286). The remaining 19 pairs could change that estimate. One missing judgment at rank 41 also leaves Precision@50 and Precision@100 unresolved.

### 2.4 Comparing the lifecycles of news events

Two events can reach the same peak share of coverage and have very different histories. One may receive a single day of concentrated reporting. Another may build gradually as an examination approaches and remain in the news as results emerge. To compare those histories, a useful distance measure must preserve differences in duration while tolerating small differences in timing.

Yang and Leskovec [\[12\]](https://cs.stanford.edu/people/jure/pubs/memeshapes-wsdm11.pdf) studied the trajectories of frequently quoted phrases in news and blogs, alongside hashtag activity on Twitter. Their K-Spectral Centroid method allows changes in amplitude and temporal alignment. For the 1,000 most frequent phrases, it achieved a lower within-cluster objective than peak-aligned, rescaled k-means (64.75 versus 76.25). They described six recurring profiles. Paparrizos and Gravano [\[13\]](https://www.paparrizos.org/papers/PaparrizosSIGMOD15.pdf) subsequently combined normalized cross-correlation with a centroid update tailored to that distance. Across 48 benchmark datasets, k-Shape achieved a higher Rand index than Euclidean k-means on 36, tied on one and scored lower on 11.

These findings motivate comparison by shape while leaving the appropriate degree of alignment open. Our study represents an episode by 15 daily shares, from five days before its peak to nine days after it. We normalize each trajectory and allow a shift of at most one day. Of the solutions with three to six groups, four gave the highest silhouette score (0.378). A second peak may reflect later reporting about the same event outside the detected interval.

### 2.5 Research gap and proposed comparisons

The studies above isolate different sources of uncertainty. In the Vietnamese corpus, an incident can be split across outlets, a term can span unrelated incidents, and total publication volume can change even when the underlying story does not. The contribution of this study is to examine these problems together and retain the articles behind each alert. Three further comparisons would help determine which design choices improve the results.

**Incident assignment.** Compare cosine similarity based on term frequency–inverse document frequency (TF-IDF) with the current combination of embeddings and entity overlap under identical time restrictions. Report B³ and pairwise F1 by event size, and inspect cases where one reference incident is split across clusters.

**Burst ranking.** Compare rankings by raw daily count, daily share, Poisson surprise alone and the full detector. Keep source eligibility and episode grouping fixed. Pool the highest-ranked candidates, conceal which method selected each one and obtain judgments before comparing Precision@25.

**Lexical corroboration.** Match episodes on rank and peak volume, then compare those with and without a corresponding term burst. Have reviewers inspect the articles without seeing branch agreement. Differences in confirmation rates would indicate how much corroboration adds beyond peak size.

## References

[1] VLUS06. [VietOnlineNews](https://huggingface.co/datasets/VLUS06/VietOnlineNews). Hugging Face dataset, snapshot bd8d2a8.

[2] T.-N. Nguyen, B. T. Tran, T.-N. Luu, T. H. Nguyen, and K.-H. Nguyen. [BKEE: Pioneering Event Extraction in the Vietnamese Language](https://aclanthology.org/2024.lrec-main.217.pdf). Proceedings of LREC-COLING, pp. 2421–2427, 2024.

[3] S. Miranda, A. Znotiņš, S. B. Cohen, and G. Barzdins. [Multilingual Clustering of Streaming News](https://aclanthology.org/D18-1483.pdf). Proceedings of EMNLP, pp. 4535–4544, 2018. [DOI](https://doi.org/10.18653/v1/D18-1483).

[4] K. K. Saravanakumar, M. Ballesteros, M. K. Chandrasekaran, and K. McKeown. [Event-Driven News Stream Clustering Using Entity-Aware Contextual Embeddings](https://aclanthology.org/2021.eacl-main.198.pdf). Proceedings of EACL, pp. 2330–2340, 2021. [DOI](https://doi.org/10.18653/v1/2021.eacl-main.198).

[5] S. Yoon, D. Lee, Y. Zhang, and J. Han. [Unsupervised Story Discovery from Continuous News Streams via Scalable Thematic Embedding](https://arxiv.org/pdf/2304.04099). Proceedings of ACM SIGIR, pp. 802–811, 2023. [DOI](https://doi.org/10.1145/3539618.3591782).

[6] G. P. C. Fung, J. X. Yu, P. S. Yu, and H. Lu. [Parameter Free Bursty Events Detection in Text Streams](https://www.vldb.org/conf/2005/papers/p181-fung.pdf). Proceedings of VLDB, pp. 181–192, 2005.

[7] J. Kleinberg. [Bursty and Hierarchical Structure in Streams](https://www.cs.cornell.edu/home/kleinber/bhs.pdf). Data Mining and Knowledge Discovery 7(4), pp. 373–397, 2003. [DOI](https://doi.org/10.1023/A:1024940629314).

[8] E. Amigó, J. Gonzalo, J. Artiles, and F. Verdejo. [A Comparison of Extrinsic Clustering Evaluation Metrics Based on Formal Constraints](https://link.springer.com/content/pdf/10.1007/s10791-008-9066-8.pdf). Information Retrieval 12, pp. 461–486, 2009. [DOI](https://doi.org/10.1007/s10791-008-9066-8).

[9] M. Feys, T. Demeester, B. Fortuna, J. Deleu, and C. Develder. [On the Robustness of Event Detection Evaluation: A Case Study](https://users.ugent.be/~cdvelder/papers/2014/feys2014fire.pdf). Proceedings of FIRE, pp. 138–141, 2014. [DOI](https://doi.org/10.1145/2824864.2824868).

[10] A. Guille and C. Favre. [Event Detection, Tracking, and Visualization in Twitter: A Mention-Anomaly-Based Approach](https://arxiv.org/pdf/1505.05657). Social Network Analysis and Mining 5, article 18, 2015. [DOI](https://doi.org/10.1007/s13278-015-0258-0).

[11] C. Di Crescenzo, G. Gavazzi, G. Legnaro, E. Troccoli, I. Bordino, and F. Gullo. [HERMEVENT: A News Collection for Emerging-Event Detection](https://fgullo.github.io/files/papers/WIMS17.pdf). Proceedings of ACM WIMS, pp. 1–10, 2017. [DOI](https://doi.org/10.1145/3102254.3102262).

[12] J. Yang and J. Leskovec. [Patterns of Temporal Variation in Online Media](https://cs.stanford.edu/people/jure/pubs/memeshapes-wsdm11.pdf). Proceedings of ACM WSDM, pp. 177–186, 2011. [DOI](https://doi.org/10.1145/1935826.1935863).

[13] J. Paparrizos and L. Gravano. [k-Shape: Efficient and Accurate Clustering of Time Series](https://www.paparrizos.org/papers/PaparrizosSIGMOD15.pdf). Proceedings of ACM SIGMOD, pp. 1855–1870, 2015. [DOI](https://doi.org/10.1145/2723372.2737793).
