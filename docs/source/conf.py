# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information
import sys
from pathlib import Path

project = 'Conclave'
copyright = '2026, Qvvonk'
author = 'Qvvonk'
release = '1.0.0b1'


sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    'sphinx.ext.autodoc',
]

templates_path = ['_templates']
exclude_patterns = []

language = 'ru'

# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output
html_static_path = ['_static']
html_logo = "_static/conclave_horizontal.png"


# --- General ---
python_maximum_signature_line_length = 99
locale_dirs = ['locales']
html_title = f'{project} {release}'
html_js_files = ['/titlebar.js']


# --- Autodoc ---
autodoc_member_order = 'groupwise'


# --- Theme ---
html_theme = 'shibuya'
html_theme_options = {
    'color_mode': 'dark',
}