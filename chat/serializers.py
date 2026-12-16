from rest_framework import serializers

from .models import Conversation, Message, Comment


class ConversationSerializer(serializers.ModelSerializer):
    participants = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = ["id", "participants", "last_message_at", "created_at"]

    def get_participants(self, obj):
        return [obj.user_one.username, obj.user_two.username]


class MessageSerializer(serializers.ModelSerializer):
    sender = serializers.CharField(source="sender.username", read_only=True)

    class Meta:
        model = Message
        fields = ["id", "conversation", "sender", "body", "sender_color", "created_at"]
        read_only_fields = ["id", "conversation", "sender", "sender_color", "created_at"]
        
class CommentSerializer(serializers.ModelSerializer):
    author = serializers.CharField(source="author.username", read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "author", "body", "created_at"]
        read_only_fields = ["id", "author", "created_at"]