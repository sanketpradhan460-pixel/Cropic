from django.contrib import admin

from .models import (
    CommunityMessage,
    Conversation,
    Crop,
    CropPrediction,
    Disease,
    FarmerProfile,
    Feedback,
    MarketListing,
)

admin.site.register(FarmerProfile)
admin.site.register(Crop)
admin.site.register(Disease)
admin.site.register(CropPrediction)
admin.site.register(Conversation)
admin.site.register(CommunityMessage)
admin.site.register(MarketListing)
admin.site.register(Feedback)
