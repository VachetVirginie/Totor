import sys
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from gemini_retry import gemini_call
from google.genai.errors import ServerError, ClientError


class RetryTests(unittest.TestCase):
    def test_temporary_overload_is_retried_then_succeeds(self):
        operation=Mock(side_effect=[ServerError(503,{'error':{'message':'busy'}}), 'audio'])
        with patch('gemini_retry.time.sleep') as sleep:
            self.assertEqual(gemini_call(operation,'Voix'),'audio')
            sleep.assert_called_once_with(20)
        self.assertEqual(operation.call_count,2)

    def test_retries_are_bounded(self):
        operation=Mock(side_effect=ServerError(503,{'error':{'message':'busy'}}))
        with patch('gemini_retry.time.sleep') as sleep:
            with self.assertRaisesRegex(RuntimeError,'trois tentatives'):
                gemini_call(operation,'Texte')
            self.assertEqual(sleep.call_count,2)
        self.assertEqual(operation.call_count,3)

    def test_quota_is_not_retried(self):
        operation=Mock(side_effect=ClientError(429,{'error':{'message':'quota'}}))
        with patch('gemini_retry.time.sleep') as sleep:
            with self.assertRaisesRegex(RuntimeError,'Quota'):
                gemini_call(operation,'Voix')
            sleep.assert_not_called()
        self.assertEqual(operation.call_count,1)
