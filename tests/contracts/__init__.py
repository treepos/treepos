"""Contract suites: the behaviour every implementation of a port keeps.

Each suite is a class of tests, not collected itself. An implementation's test file subclasses it
and says how to make one, so a fake and the real adapter are held to the same tests.
"""
