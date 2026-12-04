"""Frozen production files must match config/frozen_manifest.json (CLAUDE.md "Frozen production")."""
from scripts import frozen_manifest as fm


def test_frozen_production_files_unchanged():
    d = fm.drift()
    assert not d, ("Frozen production files changed without an approved manifest update:\n  " + "\n  ".join(d) +
                   "\nOnly the user can approve this: python -m scripts.frozen_manifest --write --reason '...'")
