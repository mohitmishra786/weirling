import pytest


@pytest.mark.asyncio
async def test_playwright_driver_starts_without_a_local_browser():
    """Rendering uses a remote browser, but the image must still run the driver."""
    from playwright.async_api import Error, async_playwright

    async with async_playwright() as pw:
        with pytest.raises(Error, match="ECONNREFUSED"):
            await pw.chromium.connect_over_cdp("http://127.0.0.1:9")
