"""Loopback test stands only. Capture transactional account emails on disk."""
import asyncio
from contextlib import asynccontextmanager
from scale_model_collection.email import FileEmailService
from scale_model_collection.jobs import Worker

KINDS = frozenset({
    'send_verification_email', 'send_password_reset_email',
    'send_email_change_email', 'send_account_deletion_email',
})

def install(app):
    settings = app.state.settings
    assert settings.environment == 'test' and settings.email_provider == 'file'
    assert settings.database_url.get_secret_value().split('@')[-1].startswith('127.0.0.1:')
    assert settings.database_url.get_secret_value().endswith('_test')
    original = app.router.lifespan_context
    async def deliver(stop):
        worker = Worker(app.state.database.sessions, settings, FileEmailService(settings.email_file_directory))
        while not stop.is_set():
            if not await worker.run_once(only_kinds=KINDS):
                try:
                    await asyncio.wait_for(stop.wait(), 2.0)
                except TimeoutError:
                    pass
    @asynccontextmanager
    async def lifespan(app):
        async with original(app) as state:
            stop = asyncio.Event()
            delivery = asyncio.create_task(deliver(stop))
            try:
                yield state
            finally:
                stop.set()
                await delivery
    app.router.lifespan_context = lifespan
