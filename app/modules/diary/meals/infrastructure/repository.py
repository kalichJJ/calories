from app.modules.diary.meals.application.use_cases import find_owned_meal


class MealRepository:
    def __init__(self, session):
        self.session = session

    async def owned(self, meal_id, user_id):
        return await find_owned_meal(self.session, meal_id, user_id)
