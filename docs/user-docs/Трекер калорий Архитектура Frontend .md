Архитектура и стэк Frontend :   
Главное архитектурное решение: Frontend — микрофронтенды 

Стэк: 

* React 19  
* TypeScript  
* Vite  
* Module Federation  
* Routing \- React Router   
* Server State \- TanStack Query   
* Client State \- Zustand  
* Frontend ecosystem

UI и формы: 

| Задача | Технология |
| :---- | :---- |
| UI Components | Mantine |
| Styling | CSS Modules |
| Forms | React Hook Form |
| Validation | Zod |
| Icons | Lucide React |
| Dates | date-fns |

Frontend архитектура \- FSD

Я рекомендую использовать @module-federation/vite. 

Как разделить приложение: 

1. Host — Shell

Port 3000  
Общий layout, navigation, authentication, providers, route composition. 

2. Diary Remote

Port 3001  
Дневник, приемы пищи, статистика. 

3. Catalog Remote

Port 3002  
Продукты, блюда, ингредиенты. 

4. Profile Remote

Port 3003  
Профиль, цели, настройки. 

5. Shared Packages

UI, API client, contracts, utilities. 

6. FastAPI Backend

Единый API для всех Remote-приложений 

Важное архитектурное решение  
Не делай Host владельцем всей бизнес-логики.  
Host должен отвечать за:

* Authentication context.  
* Navigation.  
* Общую оболочку приложения.  
* Глобальные providers.  
* Подключение Remote.  
* Обработку ошибок загрузки Remote.

А бизнес-функциональность должна находиться внутри соответствующих Remote.