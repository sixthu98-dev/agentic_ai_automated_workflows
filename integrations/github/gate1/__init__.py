"""Gate 1 identity-governance runtime package.

The package evaluates supplied, independently verified evidence. It does not
perform live GitHub Enterprise discovery or resolve credentials.
"""
from integrations.github.gate1.governance import (
    ApprovalEvidence,
    CredentialEvidence,
    EnterprisePatPolicyEvidence,
    Gate1Decision,
    Gate1Policy,
    Gate1Request,
    Gate1Evaluator,
    PrincipalEvidence,
)

__all__ = [
    "ApprovalEvidence",
    "CredentialEvidence",
    "EnterprisePatPolicyEvidence",
    "Gate1Decision",
    "Gate1Policy",
    "Gate1Request",
    "Gate1Evaluator",
    "PrincipalEvidence",
]
