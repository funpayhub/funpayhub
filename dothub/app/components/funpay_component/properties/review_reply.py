from __future__ import annotations


__all__ = [
    'ReviewReplyNode',
    'ReviewReplyProperties',
    'ReviewReplyRatingNode',
    'ReviewReplyToOfferNode',
]

from typing import Any

from pyconfigtree import Properties, BoolParameter, StringParameter
from hubplatform.i18n import I18nString
from hubplatform.app.properties_meta import PropertiesNodeMetaKeys

from dothub.app.properties import DynamicNode

from .offer_overrides import OfferOverrides


class ReviewReplyNode(Properties):
    def __init__(
        self,
        node_id: str,
        name: str,
        description: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            node_id=node_id,
            name=name,
            description=description,
            metadata={
                PropertiesNodeMetaKeys.frontend_show_subnode_values: [
                    ['review_reply_text'],
                    ['chat_reply_text'],
                ],
                **(metadata or {}),
            },
        )

        self.reply_in_review = self.attach_node(
            BoolParameter(
                node_id='reply_in_review',
                name=I18nString('Отвечать на отзыв'),
                description=I18nString('Оставлять ли ответ на отзыв.'),
                default_value=False,
            ),
        )

        self.reply_in_chat = self.attach_node(
            BoolParameter(
                node_id='reply_in_chat',
                name=I18nString('Отвечать сообщением'),
                description=I18nString('Отправлять ли ответное сообщение в чат.'),
                default_value=False,
            ),
        )

        self.review_reply_text = self.attach_node(
            StringParameter(
                node_id='review_reply_text',
                name=I18nString('Текст ответа'),
                description=I18nString('Текст ответа на отзыв.'),
                default_value='',
            ),
        )

        self.chat_reply_text = self.attach_node(
            StringParameter(
                node_id='chat_reply_text',
                name=I18nString('Текст ответного сообщения'),
                description=I18nString('Текст ответного сообщения.'),
                default_value='',
            ),
        )

    @property
    def reply_in_review_enabled(self) -> bool:
        return self.reply_in_review.value and bool(self.review_reply_text.value)

    @property
    def reply_in_chat_enabled(self) -> bool:
        return self.reply_in_review.value and bool(self.review_reply_text.value)

    @property
    def reaction_enabled(self) -> bool:
        return self.reply_in_review_enabled or self.reply_in_chat_enabled


class ReviewReplyToOfferNode(DynamicNode, ReviewReplyNode):
    mark_key = '__offer'

    def __init__(self, offer_id: str | int) -> None:
        super().__init__(
            node_id=str(offer_id),
            name=str(offer_id),
            description=I18nString(
                'Настройки ответа на отзыв / ответного сообщения для определенного лота',
            ),
            metadata={PropertiesNodeMetaKeys.frontend_allow_deletion: True},
        )


class ReviewReplyOfferOverrides(OfferOverrides[ReviewReplyToOfferNode]):
    dynamic_types = (ReviewReplyToOfferNode,)


class ReviewReplyRatingNode(ReviewReplyNode):
    def __init__(self, node_id: str, name: str, description: str) -> None:
        super().__init__(node_id=node_id, name=name, description=description)

        self.offer_overrides = self.attach_node(ReviewReplyOfferOverrides())


class ReviewReplyProperties(Properties):
    def __init__(self) -> None:
        super().__init__(
            node_id='review_reply',
            name=I18nString('⭐ Ответ на отзыв'),
            description=I18nString('Настройки ответа на отзыв / ответного сообщения.'),
        )

        self.review_5 = self.attach_node(
            ReviewReplyRatingNode(
                node_id='review_5',
                name=I18nString('⭐⭐⭐⭐⭐'),
                description=I18nString(
                    'Настройки ответа на отзыв / ответного сообщения на 5-зведночный отзыв.',
                ),
            ),
        )

        self.review_4 = self.attach_node(
            ReviewReplyRatingNode(
                node_id='review_4',
                name=I18nString('⭐⭐⭐⭐'),
                description=I18nString(
                    'Настройки ответа на отзыв / ответного сообщения на 4-зведночный отзыв.',
                ),
            ),
        )

        self.review_3 = self.attach_node(
            ReviewReplyRatingNode(
                node_id='review_3',
                name=I18nString('⭐⭐⭐'),
                description=I18nString(
                    'Настройки ответа на отзыв / ответного сообщения на 3-зведночный отзыв.',
                ),
            ),
        )

        self.review_2 = self.attach_node(
            ReviewReplyRatingNode(
                node_id='review_2',
                name=I18nString('⭐⭐'),
                description=I18nString(
                    'Настройки ответа на отзыв / ответного сообщения на 2-зведночный отзыв.',
                ),
            ),
        )

        self.review_1 = self.attach_node(
            ReviewReplyRatingNode(
                node_id='review_1',
                name=I18nString('⭐'),
                description=I18nString(
                    'Настройки ответа на отзыв / ответного сообщения на 1-зведночный отзыв.',
                ),
            ),
        )
