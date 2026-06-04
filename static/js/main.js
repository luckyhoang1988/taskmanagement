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
});
