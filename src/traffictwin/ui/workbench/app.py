"""Streamlit entry point.

This file must have no sibling directory named pages. Streamlit would discover
the implementation modules there as scripts before our router handles the URL.
"""

from traffictwin.ui.app import main

if __name__ == "__main__":
    main()
