# Research synthesis v10

The existing `comparisons` array in the briefing API is populated with up to three optional, model-proposed comparisons. Each retained comparison must cite existing evidence from at least two distinct paper records and include at least two distinct normalised excerpts. A code-owned caveat makes clear that scientific validity, independence and comparability have not been established. The model can abstain. Its classification and interpretation are not mechanically proven by citation checks.

Comparison generation shares the existing interdisciplinary analysis call; no additional model call or new configuration is introduced. If interdisciplinary analysis is disabled, fails or returns no comparisons, the array remains empty. The larger prompt/schema can increase token consumption and may reduce room for other outputs. The existing bounded request policy remains in force.

## Lens score calibration

The model's evidence-strength component is capped using the weakest cited evidence label: uncertain 0.20, limited 0.40, moderate 0.65, strong 0.85. The model's lower score is preserved, the existing weighted formula is unchanged and ranking uses the calibrated value. These are deliberately conservative engineering heuristics, not empirically calibrated confidence or validated scientific ratings. Multiple excerpts do not raise the cap. Current abstract and PDF verification labels remain limited.

## KnowledgeBridge and duplicate passages

Bridges must cite existing evidence, use a declared intermediate/advanced/expert anchor and point to a different domain outside the declared familiar-domain set. Rejections receive fixed audit labels. This does not prove that an unknown domain is actually unfamiliar to the researcher. No forced bridge is added.

PDF candidate selection compares NFKC-normalised, case-folded, whitespace-normalised text to skip repeated abstract passages and identical PDF candidates, including common typographic ligatures. The original extracted quotation and page locator remain unchanged. This is not semantic or fuzzy deduplication.

## Validation

Five added tests cover score caps, unresolved/same-paper references, repeated passages, PDF ligature duplication and end-to-end comparison persistence with audit decisions. All existing tests and the unchanged offline Trap Pack replay passed in the reconstructed Linux environment. Native Windows and live-model behaviour require separate verification. The replay uses mocked HTTP and scripted model responses; unsupported native formats are not counted as passes.
