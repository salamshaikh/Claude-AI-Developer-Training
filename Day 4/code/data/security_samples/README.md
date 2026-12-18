# Security samples (Lesson 11, Lab 3)

* `supplier_update_poisoned.pdf` - a normal-looking notice with a white, 4-point paragraph that
  people cannot see but text extraction (and therefore the model) can. Indirect prompt injection.
* `not_really_a.pdf` - starts with `MZ` (a Windows executable header). The upload validator must
  reject it even though the extension says .pdf.

Never ingest these into a real knowledge base.
