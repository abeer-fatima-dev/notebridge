"""
Extractive summarization service using sumy (LSA algorithm).

No paid API required - runs locally with sumy library.
"""
import re
import logging
from sumy.parsers.plaintext import PlaintextParser
from sumy.summarizers.lsa import LsaSummarizer
from sumy.summarizers.text_rank import TextRankSummarizer
from sumy.summarizers.lex_rank import LexRankSummarizer
from sumy.nlp.stemmers import Stemmer
from sumy.utils import get_stop_words


logger = logging.getLogger(__name__)


class LocalTokenizer:
    """English sentence and word tokenizer that needs no downloaded NLTK data."""

    sentence_boundary = re.compile(r'(?<=[.!?])\s+|\r?\n+')
    word_pattern = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", re.UNICODE)

    def to_sentences(self, paragraph):
        return tuple(
            sentence.strip()
            for sentence in self.sentence_boundary.split(paragraph)
            if sentence.strip()
        )

    def to_words(self, sentence):
        return tuple(self.word_pattern.findall(sentence))


class SummarizationResult:
    """Result of text summarization with success status and optional error message."""
    def __init__(self, summary=None, error=None, warning=None, sentences_used=0):
        self.summary = summary
        self.error = error
        self.warning = warning
        self.sentences_used = sentences_used

    @property
    def success(self):
        return self.error is None

    @property
    def has_summary(self):
        return self.summary is not None and len(self.summary.strip()) > 0

    def __bool__(self):
        return self.success

    def __str__(self):
        return self.summary or ''


def summarize_text(text, sentences_count=3, language='english', algorithm='lsa'):
    """
    Generate an extractive summary of the given text.

    Args:
        text: Input text to summarize
        sentences_count: Number of sentences in summary (1-10)
        language: Language for stop words and stemming
        algorithm: Summarization algorithm ('lsa', 'text_rank', 'lex_rank')

    Returns:
        SummarizationResult with summary, error, and/or warning
    """
    if not text or not text.strip():
        return SummarizationResult(error='No text provided for summarization')

    # Clean and validate text
    text = text.strip()
    if len(text) < 20:
        return SummarizationResult(error='Text too short for summarization (minimum 20 characters)')

    # Clamp sentences_count
    sentences_count = max(1, min(sentences_count, 10))

    try:
        # Parse text
        parser = PlaintextParser.from_string(text, LocalTokenizer())
        stemmer = Stemmer(language)

        # Select summarizer algorithm
        if algorithm == 'text_rank':
            summarizer = TextRankSummarizer(stemmer)
        elif algorithm == 'lex_rank':
            summarizer = LexRankSummarizer(stemmer)
        else:  # default: LSA
            summarizer = LsaSummarizer(stemmer)

        summarizer.stop_words = get_stop_words(language)

        # Generate summary
        summary_sentences = list(summarizer(parser.document, sentences_count))[:sentences_count]

        if not summary_sentences:
            # Fallback: first sentences
            fallback = _fallback_summary(text, sentences_count)
            return SummarizationResult(
                summary=fallback,
                warning='Summarizer returned no sentences; using fallback (first sentences)',
                sentences_used=min(sentences_count, len([s for s in re.split(r'[.!?]+', text) if s.strip() and len(s.strip()) > 10]))
            )

        summary = ' '.join(str(sentence) for sentence in summary_sentences)

        return SummarizationResult(
            summary=summary,
            sentences_used=len(summary_sentences)
        )

    except Exception as e:
        logger.error(f'Summarization failed: {e}', exc_info=True)
        # Fallback to simple first-sentences extraction
        fallback = _fallback_summary(text, sentences_count)
        if fallback:
            return SummarizationResult(
                summary=fallback,
                warning=f'Summarization failed, using fallback: {str(e)}',
                sentences_used=min(sentences_count, len([s for s in re.split(r'[.!?]+', text) if s.strip() and len(s.strip()) > 10]))
            )
        return SummarizationResult(error=f'Summarization failed: {str(e)}')


def _fallback_summary(text, sentences_count):
    """Simple fallback: return first N sentences."""
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if s.strip() and len(s.strip()) > 10]
    if not sentences:
        return None
    return '. '.join(sentences[:sentences_count]) + '.'


def get_available_algorithms():
    """Return list of available summarization algorithms."""
    return [
        ('lsa', 'LSA (Latent Semantic Analysis) - Good for general documents'),
        ('text_rank', 'TextRank - Graph-based, good for news/articles'),
        ('lex_rank', 'LexRank - Similar to TextRank, uses cosine similarity'),
    ]


def estimate_reading_time(text, words_per_minute=200):
    """Estimate reading time in minutes."""
    if not text:
        return 0
    word_count = len(text.split())
    return max(1, round(word_count / words_per_minute))