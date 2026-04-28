let currentTaskId = null;
let currentPage = 1;
let currentLimit = 20;
let currentKeyword = '';

document.addEventListener('DOMContentLoaded', function() {
    const searchForm = document.getElementById('searchForm');
    if (searchForm) {
        searchForm.addEventListener('submit', handleSearch);
    }
    
    const filterPlatform = document.getElementById('filterPlatform');
    const sortBy = document.getElementById('sortBy');
    
    if (filterPlatform) {
        filterPlatform.addEventListener('change', loadProducts);
    }
    if (sortBy) {
        sortBy.addEventListener('change', loadProducts);
    }
});

async function handleSearch(e) {
    e.preventDefault();
    
    const keyword = document.getElementById('keyword').value.trim();
    const pageLimit = document.getElementById('pageLimit').value;
    
    if (!keyword) {
        alert('请输入搜索关键词');
        return;
    }
    
    const platforms = [];
    if (document.getElementById('platformJd').checked) platforms.push('jd');
    if (document.getElementById('platformTmall').checked) platforms.push('tmall');
    
    if (platforms.length === 0) {
        alert('请至少选择一个平台');
        return;
    }
    
    try {
        const response = await fetch('/api/search', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                keyword: keyword,
                platforms: platforms,
                page_limit: parseInt(pageLimit)
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            currentTaskId = data.task_id;
            currentKeyword = keyword;
            document.getElementById('taskStatusSection').style.display = 'block';
            updateTaskStatus(currentTaskId);
            pollTaskStatus(currentTaskId);
        } else {
            alert('启动搜索失败: ' + data.error);
        }
    } catch (error) {
        console.error('Search error:', error);
        alert('搜索出错，请稍后重试');
    }
}

function updateTaskStatus(taskId) {
    const statusDiv = document.getElementById('taskStatus');
    const messageSpan = document.getElementById('statusMessage');
    
    statusDiv.className = 'alert alert-info';
    messageSpan.textContent = '正在初始化爬虫任务...';
}

async function pollTaskStatus(taskId) {
    const pollInterval = 2000;
    
    const poll = async () => {
        try {
            const response = await fetch(`/api/tasks/${taskId}`);
            const data = await response.json();
            
            if (data.success) {
                const task = data.task;
                updateStatusDisplay(task);
                
                if (task.status === 'completed') {
                    setTimeout(() => {
                        loadProducts();
                    }, 1000);
                } else if (task.status === 'failed') {
                    const statusDiv = document.getElementById('taskStatus');
                    statusDiv.innerHTML = `<div class="text-danger">搜索失败: ${task.message}</div>`;
                    statusDiv.className = 'alert alert-danger';
                } else {
                    setTimeout(poll, pollInterval);
                }
            }
        } catch (error) {
            console.error('Polling error:', error);
            setTimeout(poll, pollInterval);
        }
    };
    
    poll();
}

function updateStatusDisplay(task) {
    const statusDiv = document.getElementById('taskStatus');
    const messageSpan = document.getElementById('statusMessage');
    
    if (task.status === 'pending') {
        messageSpan.textContent = task.message || '任务等待中...';
        statusDiv.className = 'alert alert-info';
    } else if (task.status === 'running') {
        messageSpan.textContent = task.message || '正在搜索中...';
        statusDiv.className = 'alert alert-info';
    } else if (task.status === 'completed') {
        messageSpan.textContent = '搜索完成！';
        statusDiv.className = 'alert alert-success';
    }
}

async function loadProducts() {
    const keyword = currentKeyword || document.getElementById('keyword').value.trim();
    const platform = document.getElementById('filterPlatform')?.value || '';
    const sortBy = document.getElementById('sortBy')?.value || 'created_at';
    
    try {
        let url = `/api/products?page=${currentPage}&limit=${currentLimit}&sort_by=${sortBy}&sort_order=desc`;
        
        if (keyword) {
            url += `&keyword=${encodeURIComponent(keyword)}`;
        }
        if (platform) {
            url += `&platform=${platform}`;
        }
        
        const response = await fetch(url);
        const data = await response.json();
        
        if (data.success) {
            document.getElementById('resultsSection').style.display = 'block';
            renderProducts(data.data.products);
            renderPagination(data.data.total, data.data.page, data.data.limit, data.data.total_pages);
        } else {
            console.error('Load products error:', data.error);
        }
    } catch (error) {
        console.error('Load products error:', error);
    }
}

function renderProducts(products) {
    const container = document.getElementById('productsList');
    const resultCount = document.getElementById('resultCount');
    
    if (!products || products.length === 0) {
        resultCount.textContent = '0';
        container.innerHTML = `
            <div class="col-12 text-center py-5">
                <div class="display-4 text-muted mb-3">📦</div>
                <h4 class="text-muted">暂无商品</h4>
                <p class="text-muted">请尝试其他搜索关键词</p>
            </div>
        `;
        return;
    }
    
    resultCount.textContent = products.length;
    
    let html = '';
    
    products.forEach(product => {
        html += renderProductCard(product);
    });
    
    container.innerHTML = html;
}

function renderProductCard(product) {
    const platformClass = product.platform === 'jd' ? 'platform-jd' : 'platform-tmall';
    const platformName = product.platform === 'jd' ? '京东' : '天猫';
    
    return `
        <div class="col-md-3 mb-4 fade-in">
            <div class="card h-100 product-card position-relative">
                <span class="platform-badge ${platformClass}">${platformName}</span>
                <button class="btn-watch" onclick="toggleWatch('${product.product_id}')">
                    ⭐
                </button>
                ${product.image_url ? `
                    <img src="${product.image_url}" class="card-img-top" alt="${product.title}" 
                         onerror="this.src='data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%22200%22 height=%22200%22><rect fill=%22%23ddd%22 width=%22200%22 height=%22200%22/><text x=%22100%22 y=%22110%22 text-anchor=%22middle%22 fill=%22%23999%22>暂无图片</text></svg>'">
                ` : ''}
                <div class="card-body">
                    <h6 class="card-title text-truncate" style="font-size: 0.875rem; min-height: 40px;" title="${product.title}">
                        ${product.title || '未知商品'}
                    </h6>
                    <div class="mb-2">
                        <span class="price-text">¥${product.price ? product.price.toFixed(2) : '-'}</span>
                        ${product.original_price ? `<span class="original-price ms-2">¥${product.original_price.toFixed(2)}</span>` : ''}
                    </div>
                    <div class="small text-muted mb-1">
                        ${product.sales ? `销量: ${formatSales(product.sales)}` : ''}
                    </div>
                    <div class="small text-muted text-truncate" title="${product.shop}">
                        ${product.shop ? `店铺: ${product.shop}` : ''}
                    </div>
                </div>
                <div class="card-footer bg-white border-top-0">
                    <div class="d-grid gap-2">
                        <a href="${product.product_url}" target="_blank" class="btn btn-sm btn-primary">
                            去购买
                        </a>
                        <button class="btn btn-sm btn-outline-success" onclick="viewPriceHistory('${product.product_id}')">
                            价格历史
                        </button>
                    </div>
                </div>
            </div>
        </div>
    `;
}

function renderPagination(total, page, limit, totalPages) {
    const container = document.getElementById('pagination');
    
    if (totalPages <= 1) {
        container.innerHTML = '';
        return;
    }
    
    let html = '<nav><ul class="pagination">';
    
    if (page > 1) {
        html += `
            <li class="page-item">
                <a class="page-link" href="#" onclick="goToPage(${page - 1}); return false;">
                    上一页
                </a>
            </li>
        `;
    }
    
    const maxVisible = 5;
    let startPage = Math.max(1, page - Math.floor(maxVisible / 2));
    let endPage = Math.min(totalPages, startPage + maxVisible - 1);
    
    if (endPage - startPage + 1 < maxVisible) {
        startPage = Math.max(1, endPage - maxVisible + 1);
    }
    
    if (startPage > 1) {
        html += `
            <li class="page-item">
                <a class="page-link" href="#" onclick="goToPage(1); return false;">1</a>
            </li>
        `;
        if (startPage > 2) {
            html += '<li class="page-item disabled"><span class="page-link">...</span></li>';
        }
    }
    
    for (let i = startPage; i <= endPage; i++) {
        const activeClass = i === page ? 'active' : '';
        html += `
            <li class="page-item ${activeClass}">
                <a class="page-link" href="#" onclick="goToPage(${i}); return false;">${i}</a>
            </li>
        `;
    }
    
    if (endPage < totalPages) {
        if (endPage < totalPages - 1) {
            html += '<li class="page-item disabled"><span class="page-link">...</span></li>';
        }
        html += `
            <li class="page-item">
                <a class="page-link" href="#" onclick="goToPage(${totalPages}); return false;">${totalPages}</a>
            </li>
        `;
    }
    
    if (page < totalPages) {
        html += `
            <li class="page-item">
                <a class="page-link" href="#" onclick="goToPage(${page + 1}); return false;">
                    下一页
                </a>
            </li>
        `;
    }
    
    html += '</ul></nav>';
    container.innerHTML = html;
}

function goToPage(page) {
    currentPage = page;
    loadProducts();
}

function formatSales(sales) {
    if (!sales) return '0';
    if (sales >= 10000) {
        return (sales / 10000).toFixed(1) + '万+';
    }
    return sales.toString() + '+';
}

function toggleWatch(productId) {
    alert(`商品 ${productId} 关注状态已切换`);
}

function viewPriceHistory(productId) {
    window.location.href = `/watchlist?product=${productId}`;
}
