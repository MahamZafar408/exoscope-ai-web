"""Limitations page (static content)."""

import streamlit as st

st.set_page_config(page_title="Limitations · ExoScope AI", layout="wide")
st.title("Limitations")
st.markdown(
    """
**What this tool is:** a vetting aid that scores how planet-like a *known* transit signal
looks. It is not a discovery system, and a high score is **not** confirmation of a planet.

- **Trained on Kepler KOI labels.** The training set is the list of Kepler Objects of
  Interest, which is not a random sample of stars. Behaviour on other kinds of signals is
  untested.
- **Requires a known period and epoch.** The tool does not search for transits. The optional
  BLS helper is experimental and often finds harmonics or systematics.
- **Flux-only.** Many KOI false positives are identified using centroid shifts,
  contamination or other tests that a model looking only at the light curve cannot see.
- **Performance ceiling.** Even a well-trained model makes mistakes. See the Model Card for
  the measured test-set metrics, and treat them as a ceiling for real-world use.
- **Scores are not probabilities** unless the page says "Calibrated score".
- **Not suitable for discovery claims.** Do not cite a score as evidence that a planet
  exists or has been confirmed.
- **Kepler only.** No TESS or other missions. Time must be BKJD days (BJD - 2454833).
- **Preprocessing matters.** Results depend on the detrending and folding steps; a wrong
  period, epoch or duration will give a meaningless score.
"""
)
