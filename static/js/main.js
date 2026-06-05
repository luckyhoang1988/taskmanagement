// Tự ẩn các alert sau 4 giây
document.addEventListener('DOMContentLoaded', function () {
    setTimeout(function () {
        document.querySelectorAll('.alert-dismissible').forEach(function (el) {
            try {
                bootstrap.Alert.getOrCreateInstance(el).close();
            } catch (e) { /* noop */ }
        });
    }, 4000);

    // Tự submit form lọc khi đổi select (chỉ áp dụng cho select trong form GET lọc)
    document.querySelectorAll('select[data-autosubmit]').forEach(function (sel) {
        sel.addEventListener('change', function () {
            if (this.form) this.form.submit();
        });
    });

    // Bulk select trong danh sách task
    var rowChecks = document.querySelectorAll('[data-row-check]');
    var checkAll = document.querySelector('[data-check-all]');
    var bulkBar = document.getElementById('bulk-bar');
    var bulkCount = document.getElementById('bulk-count');

    function refreshBulk() {
        var selected = document.querySelectorAll('[data-row-check]:checked').length;
        if (bulkCount) bulkCount.textContent = selected;
        if (bulkBar) bulkBar.style.display = selected > 0 ? '' : 'none';
    }
    rowChecks.forEach(function (cb) { cb.addEventListener('change', refreshBulk); });
    if (checkAll) {
        checkAll.addEventListener('change', function () {
            rowChecks.forEach(function (cb) { cb.checked = checkAll.checked; });
            refreshBulk();
        });
    }

    // Checklist: tick/bỏ tick qua AJAX (cập nhật gạch ngang + thanh tiến độ)
    var csrftoken = document.cookie.split('; ').find(function (r) {
        return r.startsWith('csrftoken=');
    });
    csrftoken = csrftoken ? csrftoken.split('=')[1] : '';
    document.querySelectorAll('.js-checklist-toggle').forEach(function (cb) {
        cb.addEventListener('change', function () {
            var input = this;
            fetch(input.dataset.url, {
                method: 'POST',
                headers: { 'X-CSRFToken': csrftoken, 'Content-Type': 'application/x-www-form-urlencoded' },
            }).then(function (r) { return r.json(); }).then(function (data) {
                if (!data.ok) return;
                var label = input.closest('label').querySelector('.js-checklist-text');
                if (label) label.classList.toggle('text-decoration-line-through', data.is_done);
                if (label) label.classList.toggle('text-muted', data.is_done);
                var bar = document.getElementById('checklist-bar');
                if (bar && data.progress) bar.style.width = data.progress.percent + '%';
            }).catch(function () { input.checked = !input.checked; });
        });
    });

    // Tự cập nhật badge thông báo 20s/lần (không reload trang)
    var notifBell = document.getElementById('notif-bell');
    if (notifBell && notifBell.dataset.countUrl) {
        var badge = notifBell.querySelector('.notif-badge');
        var pollNotif = function () {
            fetch(notifBell.dataset.countUrl, { headers: { 'X-Requested-With': 'XMLHttpRequest' } })
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    if (!badge) return;
                    badge.textContent = data.count;
                    badge.classList.toggle('d-none', !data.count);
                }).catch(function () { /* bỏ qua lỗi mạng tạm thời */ });
        };
        setInterval(pollNotif, 20000);
    }

    // Chọn nhiều nhân viên: bấm mới mở, có ô tìm kiếm (Tom Select)
    if (window.TomSelect) {
        document.querySelectorAll('select.js-multiselect').forEach(function (el) {
            new TomSelect(el, {
                plugins: ['remove_button'],
                maxOptions: null,
                placeholder: el.getAttribute('data-placeholder') || 'Chọn...',
                hideSelected: true,
            });
        });
    }
});
