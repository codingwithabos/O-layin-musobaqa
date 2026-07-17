from aiogram.fsm.state import State, StatesGroup


class RegistrationStates(StatesGroup):
    full_name = State()
    birth_date = State()
    primary_phone = State()
    additional_phone = State()
    confirm = State()


class AdminLoginStates(StatesGroup):
    login = State()
    password = State()
