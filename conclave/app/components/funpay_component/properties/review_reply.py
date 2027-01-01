from __future__ import annotations


__all__ = [
    'ReviewReplyNode',
    'ReviewReplyProperties',
    'ReviewReplyRatingNode',
    'ReviewReplyToOfferIdNode',
    'ReviewReplyToOfferNameNode',
    'ReviewReplyToOfferNode',
]

from typing import Any

from pyconfigtree import Properties, BoolParameter, StringParameter

from conclave.platform.i18n import i

from conclave.app.properties.meta_keys import PropertiesNodeMetaKeys

from .offer_overrides import OfferIdNode, OfferNameNode, OfferOverrides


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
                name=i('Отвечать на отзыв'),
                description=i('Оставлять ли ответ на отзыв.'),
                default_value=False,
            ),
        )

        self.reply_in_chat = self.attach_node(
            BoolParameter(
                node_id='reply_in_chat',
                name=i('Отвечать сообщением'),
                description=i('Отправлять ли ответное сообщение в чат.'),
                default_value=False,
            ),
        )

        self.review_reply_text = self.attach_node(
            StringParameter(
                node_id='review_reply_text',
                name=i('Текст ответа'),
                description=i('Текст ответа на отзыв.'),
                default_value='',
            ),
        )

        self.chat_reply_text = self.attach_node(
            StringParameter(
                node_id='chat_reply_text',
                name=i('Текст ответного сообщения'),
                description=i('Текст ответного сообщения.'),
                default_value='',
            ),
        )

    @property
    def reply_in_review_enabled(self) -> bool:
        return self.reply_in_review.value and bool(self.review_reply_text.value)

    @property
    def reply_in_chat_enabled(self) -> bool:
        return self.reply_in_chat.value and bool(self.chat_reply_text.value)

    @property
    def reaction_enabled(self) -> bool:
        return self.reply_in_review_enabled or self.reply_in_chat_enabled


class ReviewReplyToOfferNode(ReviewReplyNode):
    def __init__(self, node_id: str, name: str) -> None:
        super().__init__(
            node_id=node_id,
            name=name,
            description=i('Настройки ответа на отзывы для этого лота.'),
            metadata={PropertiesNodeMetaKeys.frontend_allow_deletion: True},
        )

    @property
    def description(self) -> str:
        # The node does not know its rating when it is created, only its parent does.
        if not isinstance(self.parent, ReviewReplyOfferOverrides):
            return super().description

        return i(
            f'Настройки ответа на отзывы с оценкой {self.parent.rating} для этого лота. '
            f'Заменяют общие настройки для этой оценки.',
        )


class ReviewReplyToOfferIdNode(OfferIdNode, ReviewReplyToOfferNode): ...


class ReviewReplyToOfferNameNode(OfferNameNode, ReviewReplyToOfferNode): ...


class ReviewReplyOfferOverrides(
    OfferOverrides[ReviewReplyToOfferIdNode, ReviewReplyToOfferNameNode],
):
    dynamic_types = (ReviewReplyToOfferIdNode, ReviewReplyToOfferNameNode)

    def __init__(self, rating: str) -> None:
        super().__init__(
            node_id='offer_overrides',
            name=i('Для отдельных лотов'),
            description=i(
                f'Настройки ответа на отзывы с оценкой {rating} для отдельных лотов. '
                f'Заменяют общие настройки для этой оценки.',
            ),
            metadata={'emoji': '🎯'},
        )
        self.rating = rating


class ReviewReplyRatingNode(ReviewReplyNode):
    def __init__(self, node_id: str, name: str, description: str) -> None:
        super().__init__(node_id=node_id, name=name, description=description)

        self.offer_overrides = self.attach_node(ReviewReplyOfferOverrides(rating=name))


class ReviewReplyProperties(Properties):
    def __init__(self) -> None:
        super().__init__(
            node_id='review_reply',
            name=i('⭐ Ответ на отзыв'),
            description=i('Настройки ответа на отзыв / ответного сообщения.'),
        )

        self.review_5 = self.attach_node(
            ReviewReplyRatingNode(
                node_id='review_5',
                name=i('⭐⭐⭐⭐⭐'),
                description=i(
                    'Настройки ответа на отзыв / ответного сообщения на 5-зведночный отзыв.',
                ),
            ),
        )

        self.review_4 = self.attach_node(
            ReviewReplyRatingNode(
                node_id='review_4',
                name=i('⭐⭐⭐⭐'),
                description=i(
                    'Настройки ответа на отзыв / ответного сообщения на 4-зведночный отзыв.',
                ),
            ),
        )

        self.review_3 = self.attach_node(
            ReviewReplyRatingNode(
                node_id='review_3',
                name=i('⭐⭐⭐'),
                description=i(
                    'Настройки ответа на отзыв / ответного сообщения на 3-зведночный отзыв.',
                ),
            ),
        )

        self.review_2 = self.attach_node(
            ReviewReplyRatingNode(
                node_id='review_2',
                name=i('⭐⭐'),
                description=i(
                    'Настройки ответа на отзыв / ответного сообщения на 2-зведночный отзыв.',
                ),
            ),
        )

        self.review_1 = self.attach_node(
            ReviewReplyRatingNode(
                node_id='review_1',
                name=i('⭐'),
                description=i(
                    'Настройки ответа на отзыв / ответного сообщения на 1-зведночный отзыв.',
                ),
            ),
        )
