# Codespaces accessibility references

This repository keeps shared development-container settings focused on project tooling and does not force personal visual, motion, zoom, or screen-reader preferences on contributors.

For GitHub product accessibility guidance, use the [GitHub Accessibility Documentation](https://accessibility.github.com/documentation). Its screen-reader and assistive-technology guides cover Git and GitHub CLI, Visual Studio Code, GitHub Issues, Pull Requests, and repositories.

Contributors should use the accessibility features and personal settings appropriate to their assistive technology and workflow. Accessibility preferences should remain user-controlled rather than being imposed through the shared `.devcontainer/devcontainer.json` configuration.

## Runtime scope

The current repository development environment targets Node.js 22. Python 3.12 is used by the GitHub Actions validation runner. A .NET SDK or .NET lifecycle restore step is intentionally not added because the current runtime manifest does not declare a .NET project. Add a separate, explicit runtime profile when the repository includes a .NET application.
