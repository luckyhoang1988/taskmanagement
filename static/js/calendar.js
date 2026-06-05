// Lịch công việc dùng FullCalendar; nguồn sự kiện lấy từ data-feed-url của #calendar.
document.addEventListener('DOMContentLoaded', function () {
    const el = document.getElementById('calendar');
    if (!el || typeof FullCalendar === 'undefined') return;

    const cal = new FullCalendar.Calendar(el, {
        initialView: 'dayGridMonth',
        locale: 'vi',
        height: 'auto',
        headerToolbar: { left: 'prev,next today', center: 'title', right: 'dayGridMonth,timeGridWeek' },
        events: el.dataset.feedUrl,
        eventClick: function (info) {
            if (info.event.url) { info.jsEvent.preventDefault(); window.location.href = info.event.url; }
        },
        // Rê chuột vào việc → tooltip hiện đầy đủ nội dung (vì cột lịch hẹp cắt chữ)
        eventDidMount: function (info) {
            var p = info.event.extendedProps;
            function esc(s) {
                var d = document.createElement('div');
                d.textContent = s == null ? '' : s;
                return d.innerHTML;
            }
            var html =
                '<div class="text-start">' +
                '<div class="fw-bold mb-1">' + esc(info.event.title) + '</div>' +
                '<div><i class="bi bi-people"></i> ' + esc(p.assignees || '—') + '</div>' +
                '<div><i class="bi bi-flag"></i> ' + esc(p.priority) +
                ' · <i class="bi bi-flag-fill"></i> ' + esc(p.status) + '</div>' +
                '<div><i class="bi bi-clock"></i> Hạn: ' + esc(p.deadline) +
                (p.overdue ? ' <span class="text-warning">(quá hạn)</span>' : '') + '</div>' +
                '</div>';
            new bootstrap.Tooltip(info.el, {
                title: html,
                html: true,
                placement: 'top',
                container: 'body',
                trigger: 'hover',
            });
        }
    });
    cal.render();
});
