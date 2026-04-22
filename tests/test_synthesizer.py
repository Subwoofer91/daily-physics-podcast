import os
import wave
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from src.synthesizer import synthesize_podcast

def create_fake_audio_data():
    """Create a short 0.1s silent PCM byte string to simulate API output."""
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp_name = tf.name

    with wave.open(tmp_name, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(24000)
        # 0.1s * 24000 frames/s = 2400 frames
        # each frame is 2 bytes, so 4800 bytes of zeros
        wf.writeframes(b'\x00' * 4800)

    with wave.open(tmp_name, "rb") as wf:
        audio_data = wf.readframes(2400)

    os.remove(tmp_name)
    return audio_data

class TestSynthesizer(unittest.TestCase):
    def setUp(self):
        self.fake_audio_data = create_fake_audio_data()

    def _create_mock_response(self):
        response = MagicMock()
        candidate = MagicMock()
        part = MagicMock()
        part.inline_data.data = self.fake_audio_data
        candidate.content.parts = [part]
        response.candidates = [candidate]
        return response

    @patch("src.synthesizer.genai.Client")
    def test_synthesize_podcast_success(self, mock_client_cls):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client

        mock_response = self._create_mock_response()
        mock_client.models.generate_content.return_value = mock_response

        script = "Speaker 1: Hello.\n\nSpeaker 2: Hi."

        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
            output_path = tf.name

        try:
            result_path = synthesize_podcast(script, output_path)

            self.assertEqual(result_path, os.path.abspath(output_path))
            self.assertTrue(os.path.exists(output_path))
            self.assertGreater(os.path.getsize(output_path), 0)

            # Should have called generate_content once
            mock_client.models.generate_content.assert_called_once()
        finally:
            if os.path.exists(output_path):
                os.remove(output_path)

    @patch("src.synthesizer.genai.Client")
    def test_synthesize_podcast_long_script_chunking(self, mock_client_cls):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client

        mock_response = self._create_mock_response()
        mock_client.models.generate_content.return_value = mock_response

        # Create a long script > 10 turns (say, 25 paragraphs)
        paragraphs = [f"Speaker 1: Text {i}" for i in range(25)]
        script = "\n\n".join(paragraphs)

        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
            output_path = tf.name

        try:
            synthesize_podcast(script, output_path)

            # Since chunk size is 10 paragraphs, 25 paragraphs should give 3 chunks
            # 10, 10, 5 -> 3 calls
            self.assertEqual(mock_client.models.generate_content.call_count, 3)
        finally:
            if os.path.exists(output_path):
                os.remove(output_path)

    @patch("src.synthesizer.time.sleep")
    @patch("src.synthesizer.genai.Client")
    def test_synthesize_podcast_retry_success(self, mock_client_cls, mock_sleep):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client

        mock_response = self._create_mock_response()

        # First 2 calls raise Exception, 3rd call succeeds
        mock_client.models.generate_content.side_effect = [
            Exception("API Error 1"),
            Exception("API Error 2"),
            mock_response
        ]

        script = "Speaker 1: Hello."

        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
            output_path = tf.name

        try:
            synthesize_podcast(script, output_path)

            # Verify generate_content was called 3 times
            self.assertEqual(mock_client.models.generate_content.call_count, 3)
            # Verify sleep was called twice with 1 and 2
            mock_sleep.assert_any_call(1)
            mock_sleep.assert_any_call(2)
        finally:
            if os.path.exists(output_path):
                os.remove(output_path)

    @patch("src.synthesizer.time.sleep")
    @patch("src.synthesizer.genai.Client")
    def test_synthesize_podcast_retry_failure(self, mock_client_cls, mock_sleep):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client

        # All calls fail
        mock_client.models.generate_content.side_effect = Exception("Persistent API Error")

        script = "Speaker 1: Hello."

        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
            output_path = tf.name

        try:
            with self.assertRaisesRegex(RuntimeError, "Failed to synthesize chunk after retries"):
                synthesize_podcast(script, output_path)

            # Verify generate_content was called 4 times (1 initial + 3 retries)
            self.assertEqual(mock_client.models.generate_content.call_count, 4)
        finally:
            if os.path.exists(output_path):
                os.remove(output_path)

if __name__ == '__main__':
    unittest.main()
