from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from itsdangerous import URLSafeSerializer
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from cyberwave.config import settings
from cyberwave.db import get_session
from cyberwave.models import AccessLevel, Category, Post, Subscription, SubscriptionCategory, User
from cyberwave.services.links import profile_bot_link
from cyberwave.services.subscriptions import get_user_by_profile_token
from cyberwave.services.web_auth import consume_nonce, create_web_nonce

app = FastAPI(title='Cyberwave Web')
templates = Jinja2Templates(directory='web/templates')
serializer = URLSafeSerializer(settings.session_secret, salt='cyberwave-session')


async def current_user(request: Request, session: AsyncSession) -> User | None:
    raw = request.cookies.get('cw_session')
    if not raw:
        return None
    try:
        data = serializer.loads(raw)
    except Exception:  # noqa: BLE001
        return None
    return await session.get(User, data.get('user_id'))


@app.get('/health')
async def health() -> dict[str, str]:
    return {'status': 'ok'}


@app.get('/u/{profile_token}', response_class=HTMLResponse)
async def profile_page(
    request: Request,
    profile_token: str,
    session: AsyncSession = Depends(get_session),
) -> HTMLResponse:
    author = await get_user_by_profile_token(session, profile_token)
    if not author:
        return HTMLResponse('Not found', status_code=404)
    user = await current_user(request, session)
    posts = []
    can_view = False
    if user and user.id == author.id:
        can_view = True
        posts = list(await session.scalars(select(Post).where(Post.owner_id == author.id).order_by(Post.id.desc())))
    elif user:
        sub = await session.scalar(
            select(Subscription).where(
                Subscription.subscriber_id == user.id,
                Subscription.publisher_id == author.id,
                Subscription.status == 'active',
            )
        )
        if sub:
            can_view = True
            rows = await session.execute(
                select(Post)
                .outerjoin(Category, Category.id == Post.category_id)
                .outerjoin(
                    SubscriptionCategory,
                    and_(
                        SubscriptionCategory.subscription_id == sub.id,
                        SubscriptionCategory.category_id == Post.category_id,
                    ),
                )
                .where(
                    Post.owner_id == author.id,
                    (Post.is_offtopic.is_(True))
                    | (
                        (Category.access_level.in_([AccessLevel.subscribers, AccessLevel.link]))
                        & (SubscriptionCategory.enabled.is_(True))
                    ),
                )
                .order_by(Post.id.desc())
            )
            posts = [r[0] for r in rows.all()]

    bot_link = profile_bot_link(settings.bot_username, author.profile_token)
    login_link = None
    if not user:
        nonce = await create_web_nonce(session)
        login_link = f'https://t.me/{settings.bot_username}?start=web_{nonce.nonce}'

    return templates.TemplateResponse(
        'profile.html',
        {
            'request': request,
            'author': author,
            'posts': posts,
            'can_view': can_view,
            'bot_link': bot_link,
            'login_link': login_link,
        },
    )


@app.get('/auth/complete')
async def auth_complete(nonce: str, session: AsyncSession = Depends(get_session)) -> RedirectResponse:
    row = await consume_nonce(session, nonce)
    if not row or not row.user_id:
        return RedirectResponse('/?auth=failed', status_code=302)
    token = serializer.dumps({'user_id': row.user_id})
    response = RedirectResponse('/', status_code=302)
    response.set_cookie('cw_session', token, httponly=True)
    return response


@app.get('/', response_class=HTMLResponse)
async def home(request: Request) -> HTMLResponse:
    return templates.TemplateResponse('home.html', {'request': request})
