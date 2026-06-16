(function () {
  function addCopyButton(block) {
    if (block.dataset.copyButtonAdded === 'true') {
      return;
    }

    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'copy-code-button';
    button.textContent = 'Copy';
    button.addEventListener('click', async function () {
      const code = block.querySelector('code');
      if (!code) {
        return;
      }
      await navigator.clipboard.writeText(code.innerText);
      button.textContent = 'Copied';
      window.setTimeout(function () {
        button.textContent = 'Copy';
      }, 1400);
    });

    block.style.position = 'relative';
    button.style.position = 'absolute';
    button.style.right = '0.5rem';
    button.style.top = '0.5rem';
    button.style.zIndex = '1';
    block.appendChild(button);
    block.dataset.copyButtonAdded = 'true';
  }

  document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('div.highlight').forEach(addCopyButton);
  });
})();
