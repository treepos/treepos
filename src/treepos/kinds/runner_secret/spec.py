"""What every runner secret is: a value read at bootstrap."""

from treepos.framework.spec import Spec


class RunnerSecretSpec(Spec):
    """The contract's fields, of which there are none beyond the envelope's."""

    def job_secret(self) -> str:
        """The name of the job's secret it's read from. Each implementation says which."""
        raise NotImplementedError
