"""Settings the whole suite shares."""

import os

from hypothesis import settings

# Property tests run the same examples every time, with no deadline, so a slow runner never fails
# one that passes elsewhere. HYPOTHESIS_PROFILE=explore searches afresh, with more examples.
settings.register_profile("default", derandomize=True, deadline=None, max_examples=200)
settings.register_profile("explore", deadline=None, max_examples=5000)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "default"))
