# Architecture Documentation Index

This directory contains architecture decisions and specifications for distributed inference, Physical AI, Edge AI and governed change verification.

## Architecture baseline

- [Distributed Intelligence Architecture ADR — On-Device, Edge, Cloud and Hybrid Inference](on-device-edge-cloud-inference-governance.md)
- [Physical AI and Edge AI — System Architecture Specification](physical-ai-edge-ai-architecture-specification.md)
- [Diff Integrity and Execution-State Governance](diff-integrity-and-execution-state-governance.md)

## Reading order

1. Read the ADR for the decision and placement baseline.
2. Read the architecture specification for component responsibilities, authorization boundaries, safety and acceptance requirements.
3. Read the diff-integrity guide for repository, CI and runtime evidence rules.

## Governance boundary

These documents define proposed architecture and verification contracts only. They do not authorize runtime changes, model deployment, credential provisioning, infrastructure creation, device control, actuator operation, production activation or direct changes to the default branch.

All implementation remains subject to the repository's Audit → Validate → Authorize → Execute → Verify process.
