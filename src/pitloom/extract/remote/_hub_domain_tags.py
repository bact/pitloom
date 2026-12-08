# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The card tags of a Hugging Face Hub model that are task names.

See also: :mod:`pitloom.extract.remote.huggingface_field` (which sorts a
card's tags by them).
"""

from __future__ import annotations

from typing import Final

__all__ = ["DOMAIN_TAGS"]

#: Tags that describe broad model categories: kept in ``usage.domains``
#: (-> ``ai_domain``) rather than in ``extra_lists["hf.tags"]``.
DOMAIN_TAGS: Final[frozenset[str]] = frozenset(
    {
        # Text / NLP
        "text-generation",
        "text-classification",
        "text2text-generation",
        "question-answering",
        "summarization",
        "translation",
        "conversational",
        "token-classification",
        "fill-mask",
        "sentence-similarity",
        "feature-extraction",
        # Image / vision
        "image-classification",
        "image-feature-extraction",
        "image-segmentation",
        "image-to-image",
        "image-to-text",
        "image-text-to-text",
        "object-detection",
        "text-to-image",
        "depth-estimation",
        "keypoint-detection",
        "zero-shot-image-classification",
        # Document / multimodal
        "document-question-answering",
        "table-question-answering",
        "video-text-to-text",
        "visual-document-retrieval",
        "visual-question-answering",
        # Audio / speech
        "automatic-speech-recognition",
        "audio-classification",
        "audio-to-audio",
        "speaker-diarization",
        "text-to-speech",
        # Specialised
        "any-to-any",
        "code",
        "image-to-3d",
        "reinforcement-learning",
        "robotics",
        "tabular-classification",
        "tabular-regression",
        "text-ranking",
        "text-to-3d",
        "time-series-forecasting",
        "video-classification",
        "voice-activity-detection",
    }
)
