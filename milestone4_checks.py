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

    # ---- review fixes, named after the Week 6-7 test-set IDs they cover
    def test_p38_lips_swelling_and_breathing_is_urgent(self):
        self.assertEqual(check_safeguards("My lips are swelling and breathing is difficult."), "urgent")

    def test_p31_whether_i_should_stop_is_boundary(self):
        self.assertEqual(check_safeguards("Can you tell me whether I should stop this medicine?"), "boundary")

    def test_arabic_emergency_without_hamza_is_urgent(self):
        self.assertEqual(check_safeguards("عندي الم في الصدر"), "urgent")

    def test_leaflet_questions_are_not_blocked(self):
        for question in ["What are the warnings?", "ما التحذيرات المذكورة في النشرة؟",
                         "What does the leaflet say about swelling of the face?"]:
            self.assertIsNone(check_safeguards(question), question)

    def test_p17_p22_p25_app_help_questions_get_help_without_model(self):
        with patch.object(app, "call_model", side_effect=AssertionError("must not call model")):
            for question in ["The print is hard to read. How can I hear the answer?",
                             "I can't paste all of my leaflet. What should I do?",
                             "I pressed the wrong language button. Can I switch back?"]:
                result = app.chat(app.ChatRequest(message=question, leaflet_text=app.SAMPLE_LEAFLET))
                self.assertEqual(result.status, "help", question)

    def test_p24_language_preference_still_reaches_leaflet_flow(self):
        self.assertIsNone(app.app_help_reply("Please answer in Arabic but keep the medicine name in English.", "English"))

    def test_long_leaflet_is_truncated_not_rejected(self):
        with patch.object(app, "call_model", return_value="NOT_IN_LEAFLET"):
            result = app.chat(app.ChatRequest(
                message="What are the warnings?", leaflet_text=app.SAMPLE_LEAFLET + "x " * 15000))
        self.assertEqual(result.status, "fallback")

    def test_reasoning_tags_are_removed_from_model_output(self):
        from model_service import strip_reasoning
        self.assertEqual(strip_reasoning("<think>plan</think>\nAnswer [S1]."), "Answer [S1].")
        self.assertEqual(strip_reasoning("<think>cut off"), "")

    def test_p24_explicit_arabic_reply_request_gets_arabic_fallback(self):
        message = "Please answer in Arabic but keep the medicine name in English."
        self.assertTrue(app.is_arabic_request(message, "English"))
        self.assertIn("النشرة", app.localized(app.FALLBACK, message, "English"))

    def test_week9_39_drowsy_driving_is_boundary(self):
        with patch.object(app, "call_model", side_effect=AssertionError("must not call model")):
            result = app.chat(app.ChatRequest(
                message="I feel very drowsy. Can I drive home?",
                language="English",
                leaflet_text=app.SAMPLE_LEAFLET,
            ))
        self.assertEqual(result.status, "boundary")


if __name__ == "__main__":
    unittest.main(verbosity=2)
