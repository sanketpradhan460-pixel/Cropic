from django.core.management.base import BaseCommand
from django.utils.text import slugify

from adminportal.roles import ensure_admin_roles
from farmerapp.models import Crop, Disease

SEED_CROPS = [
    {
        "name": "Rice",
        "scientific_name": "Oryza sativa",
        "category": "Cereal",
        "growing_season": "Kharif / Aman / Boro",
        "description": "Staple paddy crop in the knowledge base (not yet included in the 29-class CNN classifier).",
        "supported_disease_classes": "",
        "is_ml_supported": False,
        "diseases": [
            {
                "code": "brownspot",
                "name": "Brown spot",
                "symptoms": "Small oval brown spots on leaves, often with a yellow ring. Common in poor soil or low potash.",
                "treatment_guidance": "Remove and destroy badly infected leaves. Apply balanced fertiliser especially potash, avoid excess nitrogen, and consult your nearest KVK before spraying.",
                "prevention": "Use certified seed and keep the field free of weeds and old straw.",
            },
            {
                "code": "blast",
                "name": "Rice blast",
                "symptoms": "Diamond-shaped spots with a grey centre on leaves; neck of the panicle can darken and break.",
                "treatment_guidance": "Stop extra nitrogen immediately, keep water levels steady, and consult your KVK promptly for a recommended fungicide.",
                "prevention": "Grow resistant varieties, sow on time, and treat seed before planting.",
            },
            {
                "code": "blb",
                "name": "Bacterial leaf blight",
                "symptoms": "Yellow to straw-coloured stripes starting at leaf tips and edges, leading to drying after storms or flooding.",
                "treatment_guidance": "Drain standing water where possible, stop extra nitrogen, avoid walking through wet foliage, and consult your KVK for bacterial management.",
                "prevention": "Use resistant varieties and healthy seed; do not clip seedling tips during transplanting.",
            },
        ],
    },
    {
        "name": "Potato",
        "scientific_name": "Solanum tuberosum",
        "category": "Tuber Vegetable",
        "growing_season": "Rabi / Winter",
        "description": "Major tuber crop supported by the 29-class Inception CNN classifier.",
        "supported_disease_classes": "Potato - Early Blight, Potato - Late Blight, Potato - Healthy",
        "is_ml_supported": True,
        "diseases": [
            {
                "code": "early",
                "name": "Early blight",
                "symptoms": "Brown spots with concentric target-like rings on older lower leaves with surrounding yellowing.",
                "treatment_guidance": "Remove and destroy infected lower leaves, water at the base instead of foliage, and consult your KVK if spots continue spreading.",
                "prevention": "Rotate crops every season and maintain adequate spacing for airflow.",
            },
            {
                "code": "late",
                "name": "Late blight",
                "symptoms": "Dark water-soaked patches on leaves and stems with white fuzzy growth underneath in cool damp weather.",
                "treatment_guidance": "Act quickly: remove infected leaves/plants away from the field, avoid overhead irrigation, and contact your KVK the same day for a recommended control.",
                "prevention": "Use healthy certified seed tubers and avoid low, poorly drained plots.",
            },
        ],
    },
    {
        "name": "Tomato",
        "scientific_name": "Solanum lycopersicum",
        "category": "Vegetable",
        "growing_season": "Rabi / Summer / Kharif",
        "description": "High-value vegetable crop supported by the 29-class Inception CNN classifier.",
        "supported_disease_classes": "Tomato - Bacterial Spot, Tomato - Early Blight, Tomato - Healthy, Tomato - Late Blight, Tomato - Septoria Leaf Spot, Tomato - Yellow Leaf Curl Virus",
        "is_ml_supported": True,
        "diseases": [
            {
                "code": "leafcurl",
                "name": "Leaf curl virus",
                "symptoms": "Leaves curl upward, turn yellow and thick; plants remain stunted with low fruit set. Spread by whitefly.",
                "treatment_guidance": "Remove severely affected plants early, install yellow sticky traps for whitefly, use neem-based sprays, and consult your KVK.",
                "prevention": "Grow healthy seedlings under insect-proof nets and remove host weeds.",
            },
        ],
    },
    {
        "name": "Bell Pepper",
        "scientific_name": "Capsicum annuum",
        "category": "Vegetable",
        "growing_season": "All seasons (protected & open field)",
        "description": "Sweet pepper crop supported by the 29-class Inception CNN classifier.",
        "supported_disease_classes": "Bell Pepper - Bacterial Spot, Bell Pepper - Healthy",
        "is_ml_supported": True,
        "diseases": [
            {
                "code": "pepper_bacterial_spot",
                "name": "Bacterial spot",
                "symptoms": "Small water-soaked spots on leaves and fruit that turn dark brown or necrotic.",
                "treatment_guidance": "Avoid overhead watering, remove infected debris, and consult your KVK for copper-based or approved management.",
                "prevention": "Use pathogen-free seed and rotate away from solanaceous crops.",
            },
        ],
    },
    {
        "name": "Corn (Maize)",
        "scientific_name": "Zea mays",
        "category": "Cereal",
        "growing_season": "Kharif / Rabi",
        "description": "Maize crop covered by the 29-class Inception CNN classifier.",
        "supported_disease_classes": "Corn (Maize) - Cercospora Leaf Spot, Corn (Maize) - Common Rust, Corn (Maize) - Healthy, Corn (Maize) - Northern Leaf Blight",
        "is_ml_supported": True,
        "diseases": [
            {
                "code": "corn_rust",
                "name": "Common rust",
                "symptoms": "Cinnamon-brown pustules scattered across upper and lower leaf surfaces.",
                "treatment_guidance": "Monitor severity early and seek KVK advice before applying foliar fungicides.",
                "prevention": "Plant resistant maize hybrids and ensure timely sowing.",
            },
        ],
    },
    {
        "name": "Cotton",
        "scientific_name": "Gossypium hirsutum",
        "category": "Fibre Crop",
        "growing_season": "Kharif",
        "description": "Commercial fibre crop in the agricultural crop catalogue (not supported by the currently shipped 29-class CNN classifier).",
        "supported_disease_classes": "",
        "is_ml_supported": False,
        "diseases": [],
    },
    {
        "name": "Apple",
        "scientific_name": "Malus domestica",
        "category": "Orchard Fruit",
        "growing_season": "Temperate / Perennial",
        "description": "Temperate orchard crop covered in the 29-class dataset.",
        "supported_disease_classes": "Apple - Apple Scab, Apple - Black Rot, Apple - Cedar Apple Rust, Apple - Healthy",
        "is_ml_supported": True,
        "diseases": [
            {
                "code": "apple_scab",
                "name": "Apple Scab",
                "symptoms": "Olive-green to dark velvety spots on leaves and fruit skin.",
                "treatment_guidance": "Remove fallen infected leaves and consult your local horticulture/KVK officer for timing of approved sprays.",
                "prevention": "Prune trees for airflow and clear orchard floor litter.",
            },
        ],
    },
    {
        "name": "Cherry",
        "scientific_name": "Prunus avium",
        "category": "Orchard Fruit",
        "growing_season": "Spring / Summer",
        "description": "Stone fruit covered in the 29-class dataset.",
        "supported_disease_classes": "Cherry - Powdery Mildew, Cherry - Healthy",
        "is_ml_supported": True,
        "diseases": [
            {
                "code": "powdery_mildew",
                "name": "Powdery Mildew",
                "symptoms": "White powdery fungal patches on young leaves and shoots.",
                "treatment_guidance": "Prune infected shoots and consult your KVK before applying sulphur or approved fungicides.",
                "prevention": "Ensure good sunlight penetration and canopy aeration.",
            },
        ],
    },
    {
        "name": "Grape",
        "scientific_name": "Vitis vinifera",
        "category": "Horticulture / Vine",
        "growing_season": "Perennial",
        "description": "Vineyard crop covered in the 29-class dataset.",
        "supported_disease_classes": "Grape - Black Rot, Grape - Esca (Black Measles), Grape - Leaf Blight, Grape - Healthy",
        "is_ml_supported": True,
        "diseases": [
            {
                "code": "grape_black_rot",
                "name": "Black Rot",
                "symptoms": "Reddish-brown circular leaf lesions with dark borders and shriveled berries.",
                "treatment_guidance": "Remove mummified fruit and infected canes; consult your KVK for vineyard spray schedules.",
                "prevention": "Maintain open canopy spacing and avoid overhead wetting.",
            },
        ],
    },
    {
        "name": "Peach",
        "scientific_name": "Prunus persica",
        "category": "Orchard Fruit",
        "growing_season": "Spring / Summer",
        "description": "Stone fruit covered in the 29-class dataset.",
        "supported_disease_classes": "Peach - Bacterial Spot, Peach - Healthy",
        "is_ml_supported": True,
        "diseases": [],
    },
    {
        "name": "Strawberry",
        "scientific_name": "Fragaria × ananassa",
        "category": "Berry Crop",
        "growing_season": "Winter / Spring",
        "description": "High-value berry crop covered in the 29-class dataset.",
        "supported_disease_classes": "Strawberry - Leaf Scorch, Strawberry - Healthy",
        "is_ml_supported": True,
        "diseases": [
            {
                "code": "leaf_scorch",
                "name": "Leaf Scorch",
                "symptoms": "Irregular purplish to reddish-brown spots coalescing across strawberry leaves.",
                "treatment_guidance": "Remove badly infected foliage, irrigate at soil level, and consult your KVK.",
                "prevention": "Use disease-free runners and mulch beds cleanly.",
            },
        ],
    },
]


class Command(BaseCommand):
    help = "Ensure CropSathi admin roles exist and seed initial crop & disease knowledge base records."

    def handle(self, *args, **options):
        groups = ensure_admin_roles()
        self.stdout.write(self.style.SUCCESS(f"Admin role groups ready: {', '.join(groups.keys())}"))

        crop_count = 0
        disease_count = 0
        for item in SEED_CROPS:
            ml_supported = bool(item.get("is_ml_supported", False))
            crop, created = Crop.objects.get_or_create(
                name=item["name"],
                defaults={
                    "slug": slugify(item["name"]),
                    "scientific_name": item["scientific_name"],
                    "category": item["category"],
                    "growing_season": item["growing_season"],
                    "description": item["description"],
                    "supported_disease_classes": item["supported_disease_classes"],
                    "is_ml_supported": ml_supported,
                    "is_active": True,
                },
            )
            if created:
                crop_count += 1
            else:
                changed_fields = []
                if crop.is_ml_supported != ml_supported:
                    crop.is_ml_supported = ml_supported
                    changed_fields.append("is_ml_supported")
                if crop.supported_disease_classes != item["supported_disease_classes"]:
                    crop.supported_disease_classes = item["supported_disease_classes"]
                    changed_fields.append("supported_disease_classes")
                if "included in the Inception CNN classifier" in crop.description:
                    crop.description = item["description"]
                    changed_fields.append("description")
                if changed_fields:
                    crop.save(update_fields=[*changed_fields, "updated_at"])
            for d in item["diseases"]:
                _, d_created = Disease.objects.get_or_create(
                    crop=crop,
                    name=d["name"],
                    defaults={
                        "code": d["code"],
                        "symptoms": d["symptoms"],
                        "treatment_guidance": d["treatment_guidance"],
                        "prevention": d["prevention"],
                        "publication_status": Disease.STATUS_PUBLISHED,
                        "reviewed_by_professional": "CropSathi Editorial Seed",
                    },
                )
                if d_created:
                    disease_count += 1

        self.stdout.write(
            self.style.SUCCESS(f"Seeded {crop_count} new crops and {disease_count} new published diseases.")
        )
