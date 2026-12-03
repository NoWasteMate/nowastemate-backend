from app.vocabulary.off_product_types import OFF_PRODUCT_TYPES
import csv
import os

PRODUCT_TYPES = OFF_PRODUCT_TYPES

# Hand edited additions, kept out of off_product_types.py because the import script rewrites that file
# Types the OFF list doesn't have, found the same way as the synonyms below
# Category and diet flags are copied from the parent like scripts/OFF_types.py does, as OFF has
# "minced beef" under "beef meat" and "ground nutmeg" under "nutmeg"
# The sodas are "beverage" by hand, their parent "carbonated water" is "other"
EXTRA_TYPES = {
    "ground-turkey": {
        "name": "ground turkey", "parents": ["turkey-meat"], "synonyms": ["minced turkey"],
        "category": "meat", "allergens": [],
        "vegan": "no", "vegetarian": "no", "glutenFree": "maybe",
    },
    "ground-cinnamon": {
        "name": "ground cinnamon", "parents": ["cinnamon"], "synonyms": [],
        "category": "other", "allergens": [],
        "vegan": "yes", "vegetarian": "yes", "glutenFree": "maybe",
    },
    "ground-cumin": {
        "name": "ground cumin", "parents": ["cumin"], "synonyms": [],
        "category": "other", "allergens": [],
        "vegan": "yes", "vegetarian": "yes", "glutenFree": "maybe",
    },
    "minced-garlic": {
        "name": "minced garlic", "parents": ["garlic"], "synonyms": [],
        "category": "produce", "allergens": [],
        "vegan": "yes", "vegetarian": "yes", "glutenFree": "maybe",
    },
    "baking-soda": {
        "name": "baking soda", "parents": [], "synonyms": ["bicarbonate of soda", "sodium bicarbonate"],
        "category": "other", "allergens": [],
        "vegan": "yes", "vegetarian": "yes", "glutenFree": "maybe",
    },
    "chili-flakes": {
        "name": "chili flakes", "parents": ["chili-pepper"],
        "synonyms": ["chilli flakes", "red pepper flakes", "crushed red pepper"],
        "category": "produce", "allergens": [],
        "vegan": "yes", "vegetarian": "yes", "glutenFree": "maybe",
    },
    "italian-seasoning": {
        "name": "italian seasoning", "parents": ["herbs-and-spices"], "synonyms": [],
        "category": "produce", "allergens": [],
        "vegan": "yes", "vegetarian": "yes", "glutenFree": "maybe",
    },
    "soda": {
        "name": "soda", "parents": ["carbonated-water"], "synonyms": ["soft drink"],
        "category": "beverage", "allergens": [],
        "vegan": "maybe", "vegetarian": "maybe", "glutenFree": "maybe",
    },
    "lemon-lime-soda": {
        "name": "lemon lime soda", "parents": ["soda"], "synonyms": [],
        "category": "beverage", "allergens": [],
        "vegan": "maybe", "vegetarian": "maybe", "glutenFree": "maybe",
    },
}

for key, product_type in EXTRA_TYPES.items():
    PRODUCT_TYPES[key] = product_type

# Names with no match in saved recipes and in a list of common ingredients proposed by Claude Opus 5.5
# The OFF list has a type for each of these under a different name
EXTRA_SYNONYMS = {
    "wheat-flour": ["all purpose flour", "plain flour"],
    # OFF uses the British word. Both forms because "cookies" is cleaned to "cooky", not "cookie"
    "biscuit": ["cookie", "cookies"],
    "minced-pork": ["ground pork"],
    "jalapeno-pepper": ["jalapeno"],
    "beef-steak": ["steak"],
}

for key, synonyms in EXTRA_SYNONYMS.items():
    PRODUCT_TYPES[key]["synonyms"].extend(synonyms)

#ref https://www.geeksforgeeks.org/python/load-csv-data-into-list-and-dictionary-using-python/
#https://stackoverflow.com/questions/1602934/check-if-a-given-key-already-exists-in-a-dictionary
#https://stackoverflow.com/questions/1024847/how-can-i-add-new-keys-to-a-dictionary
#https://stackoverflow.com/questions/7165749/open-file-in-a-relative-location-in-python
#https://stackoverflow.com/a/55679854
#we grab the values from the csv and attach them to the existing product types, that was they can easily be displayed in the frontend.

file_dir = os.path.dirname(os.path.realpath(__file__))
print (file_dir)
file_name = os.path.join(file_dir, "produce_guidance.csv")

with open(file_name, 'r') as data:
  for line in csv.DictReader(data):
    if line["match_key"] in PRODUCT_TYPES:
        
        #https://discuss.python.org/t/import-csv-null-values/50280/3
        #noticed that the objects were coming in with empty string instead of just null which was breaking the checks in frontend
        #call in get_product_types handles setting the field regardless, but this will ensure it is null if no data is found
        
        if line["Pantry_Guidance"] != "":
            PRODUCT_TYPES[line["match_key"]]["pantryGuidance"] = line["Pantry_Guidance"]
        
        if line["Fridge_Guidance"] != "":
            PRODUCT_TYPES[line["match_key"]]["fridgeGuidance"] = line["Fridge_Guidance"]
        
        if line["Pantry_tips"] != "":
            PRODUCT_TYPES[line["match_key"]]["pantryTips"] = line["Pantry_tips"]

        if line["Refrigerate_tips"] != "":
            PRODUCT_TYPES[line["match_key"]]["fridgeTips"] = line["Refrigerate_tips"]

    else:
       print(f'{line["match_key"]} was not found and should be reviewed')
        


# Bump when the list changes so the app only downloads a new copy when needed
#bumped to 3 and 4 with the produce_guidance list added
VERSION = 4
