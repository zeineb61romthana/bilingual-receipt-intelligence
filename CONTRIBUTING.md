# Contribution Guidelines

Thank you for your interest in contributing to the Bilingual Receipt Intelligence System!

## How to Contribute

### Reporting Issues
1. Check if issue already exists
2. Provide clear description and reproduction steps
3. Include environment details (OS, Python version, etc.)
4. Attach relevant logs or screenshots

### Submitting Changes
1. Fork the repository
2. Create feature branch: `git checkout -b feature/your-feature`
3. Make changes and add tests
4. Ensure all tests pass: `pytest tests/ -v`
5. Commit with clear messages: `git commit -m "Add feature X"`
6. Push to branch: `git push origin feature/your-feature`
7. Open Pull Request

### Code Standards
- Type hints required (TypedDicts for data models)
- Docstrings for all functions and classes
- 88-character line length
- Black code style
- Comprehensive error handling
- Logging at key points

### Testing Requirements
- All new features must have tests
- Tests must pass before merging
- Maintain or improve code coverage

### Documentation
- Update README if adding new features
- Add docstrings for API changes
- Include examples for new functionality

## Development Setup

```bash
# Clone and setup
git clone https://github.com/YOUR_USERNAME/bilingual-receipt-intelligence.git
cd bilingual-receipt-intelligence
conda env create -f environment.yml
conda activate receipt-intelligence
pip install -e ".[dev]"

# Run tests
pytest tests/ -v

# Format code
black src/ tests/
```

## Questions?
Open an issue with the `question` label or start a discussion.

---

Thank you for contributing! 🙏
