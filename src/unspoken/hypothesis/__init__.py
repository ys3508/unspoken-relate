"""Phase 6: competing hypotheses, evidence independence, knowledge gaps and next best evidence.

Pure rules live in `rules` (hypotheses and gaps), `independence` (source overlap and circular
corroboration) and `nbe` (next best evidence). They take plain dicts read from the graph and do no
I/O. `engine` reads the graph, calls them, and writes versioned derived objects. Synthetic
development only: rule version `hyp/0.1-unvalidated`, no probabilities, no diagnoses.
"""
