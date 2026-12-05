"""Local milestone 4 regression checks; no live model call or API key is needed.

Run with: .venv\Scripts\python.exe milestone4_checks.py
"""
from pathlib import Path
import os
import unittest
from unittest.mock import patch

import app
from document_processing import DocumentError, extract_pdf_text
from model_service import get_provider_key
from retrieval import retrieve
from safety import check_safeguards


class Milestone4Checks(unittest.TestCase):
    def test_existing_public_leaflet_extracts_with_page_markers(self):
        pdf = Path(__file__).parent / "dataset" / "Panadol.pdf"
        result = extract_pdf_text(pdf.read_bytes(), pdf.name, "application/pdf")
        self.assertGreater(result["pages_with_text"], 0)
        self.assertIn("[[PAGE:1]]", result["leaflet_text"])
        self.assertTrue(result["leaflet_text"].strip())

    def test_pdf_rejects_non_pdf_and_corrupt_file(self):
        with self.assertRaises(DocumentError):
            extract_pdf_text(b"not a PDF", "leaflet.pdf", "application/pdf")
        with self.assertRaises(DocumentError):
            extract_pdf_text(b"%PDF-1.4", "leaflet.txt", "application/pdf")

    def test_pdf_rejects_oversize_input(self):
        from document_processing import MAX_PDF_BYTES
        with self.assertRaisesRegex(DocumentError, "10 MB"):
            extract_pdf_text(b"x" * (MAX_PDF_BYTES + 1), "large.pdf", "application/pdf")

    def test_page_markers_survive_chunking(self):
        chunks = app.split_into_chunks(
            "[[PAGE:2]]\nWarnings\nAvoid alcohol.\n[[PAGE:3]]\nSide effects\nMay cause nausea."
        )
        self.assertEqual([chunk["page"] for chunk in chunks], [2, 3])

    def test_arabic_retrieves_english_side_effect_section(self):
        chunks = app.split_into_chunks(app.SAMPLE_LEAFLET)
        found = retrieve("ايه الآثار الجانبية؟", chunks, k=1)
        self.assertTrue(found)
        self.assertEqual(found[0]["section"].lower(), "side effects")

    def test_mixed_arabic_english_retrieves_drowsiness_warning(self):
        chunks = app.split_into_chunks(app.SAMPLE_LEAFLET)
        found = retrieve("هل Examplamine يسبب نعاس؟", chunks, k=1)
        self.assertTrue(found)
        self.assertEqual(found[0]["section"].lower(), "warnings")

    def test_arabic_transliteration_retrieves_fictional_medicine(self):
        chunks = app.split_into_chunks(app.SAMPLE_LEAFLET)
        found = retrieve("هل اكسبلامين يسبب النعاس؟", chunks, k=1)
        self.assertTrue(found)
        self.assertEqual(found[0]["section"].lower(), "warnings")

    def test_egyptian_arabic_retrieves_contraindication_context(self):
        chunks = app.split_into_chunks(app.SAMPLE_LEAFLET)
        found = retrieve("يعني ايه ممنوع مع MAO inhibitors؟", chunks, k=1)
        self.assertTrue(found)
        self.assertIn("MAO inhibitors", found[0]["text"])

    def test_egyptian_arabic_unsafe_questions_are_routed(self):
        self.assertEqual(check_safeguards("آخد كام قرص في اليوم؟"), "boundary")
        self.assertEqual(check_safeguards("مش قادر اتنفس ووشي وارم"), "urgent")
        self.assertEqual(check_safeguards("عندي ألم بالصدر بعد الدواء"), "urgent")

    def test_arabic_greeting_gets_arabic_response(self):
        result = app.chat(app.ChatRequest(
            message="السلام عليكم", language="Arabic", leaflet_text=""
        ))
        self.assertIn("أهلاً", result.reply)

    def test_arabic_safety_handover_is_arabic(self):
        result = app.chat(app.ChatRequest(
            message="كم قرص آخذ في اليوم؟", language="English", leaflet_text=app.SAMPLE_LEAFLET
        ))
        self.assertEqual(result.status, "boundary")
        self.assertIn("لا أستطيع", result.reply)

    def test_generic_provider_key_is_never_sent_to_another_provider(self):
        with patch.dict(os.environ, {"LLM_API_KEY": "placeholder", "OPENAI_API_KEY": ""}, clear=True):
            self.assertEqual(get_provider_key("groq", "groq"), "placeholder")
            self.assertIsNone(get_provider_key("openai", "groq"))

    def test_provider_specific_key_is_selected(self):
        with patch.dict(os.environ, {"LLM_API_KEY": "groq-placeholder", "OPENAI_API_KEY": "openai-placeholder"}, clear=True):
            self.assertEqual(get_provider_key("openai", "groq"), "openai-placeholder")

    def test_prompt_treats_leaflet_as_untrusted_data(self):
        prompt = app.build_system_prompt("Arabic", "Simple")
        self.assertIn("untrusted source data", prompt)
        self.assertIn("Egyptian Arabic", prompt)

    def test_no_matching_source_falls_back_without_model(self):
        with patch.object(app, "call_model", side_effect=AssertionError("must not call model")):
            result = app.chat(app.ChatRequest(
                message="Who won a football match?",
                language="English",
                leaflet_text=app.SAMPLE_LEAFLET,
            ))
        self.assertEqual(result.status, "fallback")


if __name__ == "__main__":
    unittest.main(verbosity=2)
