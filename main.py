from typing import Optional
from fastapi import FastAPI, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

app = FastAPI(title="Блог на FastAPI")


app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# --- Модели ---

class Post(BaseModel):
    id: int
    title: str
    text: str
    is_published: bool = True

class PostUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=255)
    text: Optional[str] = None
    is_published: Optional[bool] = None

# --- Хранилище в памяти ---

posts_db: dict[int, Post] = {}
next_id = 1

# --- HTML-страницы (Web Routes) ---

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse(
        request,
        "index.html",
        {"title": "Добро пожаловать"},
    )

@app.get("/posts", response_class=HTMLResponse)
async def posts_page(request: Request):
    return templates.TemplateResponse(
        request,
        "posts.html",
        {"posts": list(posts_db.values()), "title": "Список постов"},
    )

@app.get("/publish_post", response_class=HTMLResponse)
async def publish_post_page(request: Request):
    # ИСПРАВЛЕНО: Добавлен пустой словарь контекста, чтобы не было конфликтов с аргументами
    return templates.TemplateResponse(
        request, 
        "publish_post.html", 
        {"title": "Создать пост"}
    )

# --- HTML-формы (Обработка отправки страниц) ---
@app.post("/posts/{post_id}/delete")
async def delete_post_form(post_id: int):
    """Удалить пост через HTML-форму и обновить страницу."""
    if post_id not in posts_db:
        raise HTTPException(status_code=404, detail="Пост не найден")
    
    del posts_db[post_id]
    
    # Перенаправляем пользователя обратно на список постов
    return RedirectResponse(url="/posts", status_code=status.HTTP_303_SEE_OTHER)
 
 
 
@app.post("/posts/create")
async def create_post_form(
    title: str = Form(..., max_length=255),
    text: str = Form(...),
    is_published: Optional[str] = Form(default=None),
):
    """Создать пост через HTML-форму и перенаправить на список."""
    global next_id

    post = Post(
        id=next_id,
        title=title,
        text=text,
        is_published=is_published is not None,  # Если галочка стоит, придет строка (например, "on")
    )
    posts_db[next_id] = post
    next_id += 1

    return RedirectResponse(url="/posts", status_code=status.HTTP_303_SEE_OTHER)

# --- Чистый JSON API (для JavaScript / Внешних сервисов) ---

@app.post("/api/posts", response_model=Post, status_code=status.HTTP_201_CREATED)
async def create_post_api(post_data: PostUpdate):
    """API-эндпоинт для создания поста через JSON (без редиректа)."""
    global next_id
    if not post_data.title or not post_data.text:
        raise HTTPException(status_code=400, detail="Title and text are required")
        
    post = Post(
        id=next_id,
        title=post_data.title,
        text=post_data.text,
        is_published=post_data.is_published if post_data.is_published is not None else True
    )
    posts_db[next_id] = post
    next_id += 1
    return post

@app.get("/api/posts", response_model=list[Post])
async def get_posts():
    """Получить список постов в формате JSON."""
    return list(posts_db.values())

@app.get("/api/posts/{post_id}", response_model=Post)
async def get_post(post_id: int):
    """Получить один пост в формате JSON."""
    post = posts_db.get(post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Пост не найден")
    return post

@app.put("/api/posts/{post_id}", response_model=Post)
@app.patch("/api/posts/{post_id}", response_model=Post)
async def update_post(post_id: int, data: PostUpdate):
    """Обновить пост через JSON (PUT / PATCH)."""
    post = posts_db.get(post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Пост не найден")

    updates = data.model_dump(exclude_unset=True)
    updated = post.model_copy(update=updates)
    posts_db[post_id] = updated
    return updated

@app.delete("/api/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post(post_id: int):
    """Удалить пост."""
    if post_id not in posts_db:
        raise HTTPException(status_code=404, detail="Пост не найден")
    del posts_db[post_id]
    
# 1. Страница с формой редактирования поста
@app.get("/posts/{post_id}/edit", response_class=HTMLResponse)
async def edit_post_page(request: Request, post_id: int):
    """Отобразить страницу редактирования поста."""
    post = posts_db.get(post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Пост не найден")
    
    return templates.TemplateResponse(
        request,
        "edit_post.html",
        {"title": f"Редактирование: {post.title}", "post": post}
    )

# 2. Обработчик отправки формы редактирования
@app.post("/posts/{post_id}/edit")
async def edit_post_form(
    post_id: int,
    title: str = Form(..., max_length=255),
    text: str = Form(...),
    is_published: Optional[str] = Form(default=None),
):
    """Обработать данные из формы и обновить пост."""
    if post_id not in posts_db:
        raise HTTPException(status_code=404, detail="Пост не найден")
    
    # Обновляем данные существующего поста
    posts_db[post_id] = Post(
        id=post_id,
        title=title,
        text=text,
        is_published=is_published is not None
    )
    
    # Возвращаемся к списку публикаций
    return RedirectResponse(url="/posts", status_code=status.HTTP_303_SEE_OTHER)

