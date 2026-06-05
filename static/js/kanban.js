// Bảng Kanban: kéo-thả thẻ công việc để đổi trạng thái qua AJAX.
// URL cập nhật lấy từ thuộc tính data-update-url trên .kanban-board.
(function () {
    const board = document.querySelector('.kanban-board');
    if (!board) return;
    const updateUrl = board.dataset.updateUrl;
    const csrftoken = document.cookie.split('; ').find(r => r.startsWith('csrftoken='))?.split('=')[1];
    let dragged = null;

    document.querySelectorAll('.kanban-card').forEach(card => {
        card.addEventListener('dragstart', () => { dragged = card; card.classList.add('dragging'); });
        card.addEventListener('dragend', () => card.classList.remove('dragging'));
    });

    document.querySelectorAll('.kanban-col').forEach(col => {
        col.addEventListener('dragover', e => { e.preventDefault(); col.classList.add('drag-over'); });
        col.addEventListener('dragleave', () => col.classList.remove('drag-over'));
        col.addEventListener('drop', e => {
            e.preventDefault();
            col.classList.remove('drag-over');
            if (!dragged) return;
            const body = new URLSearchParams({ task_id: dragged.dataset.taskId, status: col.dataset.status });
            fetch(updateUrl, {
                method: 'POST',
                headers: { 'X-CSRFToken': csrftoken, 'Content-Type': 'application/x-www-form-urlencoded' },
                body: body,
            }).then(r => r.json()).then(data => {
                if (data.ok) {
                    col.appendChild(dragged);
                } else {
                    alert(data.error || 'Cập nhật thất bại');
                }
            }).catch(() => alert('Lỗi kết nối'));
        });
    });
})();
