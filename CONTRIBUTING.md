# Contributing to The CHAVPK — The ChitraHarsha Chaitanya

Thank you for your interest in contributing! This project is an independent pre-registration venture by Harshul Aggarwal. Contributions, suggestions, and improvements are welcome.

## 🛠 Development Setup

```bash
git clone https://github.com/infinity-aggarwalharshul/The-CHAVPK-Chaitanya-AI-App.git
cd The-CHAVPK-Chaitanya-AI-App
python server.py   # Starts at http://127.0.0.1:8000
```

Requirements: **Python 3.11+** only — no pip install needed.

## 📋 Contribution Guidelines

### What We Welcome
- Bug fixes and performance improvements
- New i18n translations (beyond the current 10 languages)
- UI/UX improvements to existing tabs
- Documentation improvements
- Security hardening suggestions (responsible disclosure only)

### What We Don't Accept
- Changes to UPI ID or payment destination
- Removal of pre-registration venture disclosures
- External Python dependency additions (must remain stdlib-only)
- Changes to founder credentials or branding

## 🔀 Pull Request Process

1. **Fork** the repository
2. **Create a branch**: `git checkout -b feature/your-feature-name`
3. **Make your changes** — keep commits focused and atomic
4. **Test your changes**:
   ```bash
   python -m py_compile server.py
   python -m unittest discover -s tests -v
   node --test tests/problem_solver.test.cjs
   ```
5. **Commit** with a clear message:
   ```
   feat: Add Persian (fa) language support
   fix: Correct OTP expiry timer in IndexedDB fallback
   docs: Update API endpoint examples in docs/API.md
   ```
6. **Push** and open a Pull Request against `main`

## 📝 Commit Message Format

Use conventional commits:
- `feat:` — New feature
- `fix:` — Bug fix
- `docs:` — Documentation only
- `style:` — Formatting, no logic change
- `refactor:` — Code restructure, no feature change
- `test:` — Adding or updating tests
- `chore:` — Maintenance tasks

## 🔒 Security

If you discover a security vulnerability, please **do not** open a public issue. Email directly: `harshulaggarwal004@gmail.com`

## 📜 Code Style

- **HTML/CSS/JS**: Consistent indentation (2 spaces), clear variable names
- **Python**: Follow PEP 8, type hints where practical, stdlib only
- **Comments**: Explain *why*, not *what*

## ⚖️ License

By contributing, you agree your contributions will be licensed under the [MIT License](LICENSE).

---

*The ChitraHarshaVPK Ventures — Independent pre-registration venture by Harshul Aggarwal*
