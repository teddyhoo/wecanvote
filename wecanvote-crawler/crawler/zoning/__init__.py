"""Zoning document analysis — download, parse, extract, and build timelines.

Modules:
    schemas          — dataclasses for ZoningMatter, ZoningEvent, ParsedDocument
    downloader       — download zoning PDFs from probe report queues
    pdf_parser       — pdfplumber text/table extraction with section detection
    matter_extractor — regex-based structured field extraction
    timeline_builder — cross-meeting matter linkage and event timeline assembly
"""
