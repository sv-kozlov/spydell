# Жизненный цикл мобильного приложения. Примеры

[К справочнику](../mobile-app-architecture.md) · [Лицензия](../LICENSE.txt)

Фрагменты из исходного руководства на английском. Пометки Good и Bad передают оценку автора примера. Это материал для разбора, включая намеренные ошибки. Код не проверен на вашем проекте. Выбор библиотек, сроки и числа в примерах не задают требований.

### Good — Unidirectional data flow with StateFlow (Android)
```kotlin
class OrderViewModel(private val repo: OrderRepository) : ViewModel() {
    private val _state = MutableStateFlow(OrderUiState())
    val state: StateFlow<OrderUiState> = _state.asStateFlow()

    fun load() = viewModelScope.launch {
        repo.observeOrders()
            .catch { e -> _state.update { it.copy(isLoading = false, error = e.message) } }
            .collect { orders -> _state.update { it.copy(items = orders, isLoading = false) } }
    }
}
```

### Bad — Mutable state scattered across Composables
```kotlin
@Composable fun OrderList() {
    var orders by remember { mutableStateOf<List<Order>>(emptyList()) }
    LaunchedEffect(Unit) { orders = ApiClient.fetchOrders() } // network in composable
}
// State lost on rotation; untestable without UI; no error state
```

### Good — Consumer-side repository interface
```kotlin
interface OrderRepository {
    fun observeOrders(): Flow<List<Order>>
    suspend fun sync()
}
class DefaultOrderRepository(private val dao: OrderDao, private val api: OrderApi) : OrderRepository { ... }
```

### Bad — ViewModel calling API directly
```kotlin
class OrderViewModel(private val api: OrderApi) : ViewModel() {
    fun load() = viewModelScope.launch { val orders = api.fetchOrders() }
    // Skips repository; untestable; can't swap to local cache
}
```

### Good — State hoisting in Compose
```kotlin
@Composable
fun OrderScreen(state: OrderUiState, onRetry: () -> Unit, onItemClick: (String) -> Unit) {
    when {
        state.isLoading -> CircularProgressIndicator()
        state.error != null -> ErrorView(state.error, onRetry)
        state.items.isEmpty() -> EmptyView()
        else -> LazyColumn { items(state.items) { OrderItem(it, onItemClick) } }
    }
}

@Composable
fun OrderRoute(vm: OrderViewModel = hiltViewModel()) {
    val state by vm.state.collectAsStateWithLifecycle()
    OrderScreen(state, onRetry = vm::load, onItemClick = vm::selectOrder)
}
```

### Good — NavigationStack on iOS
```swift
struct AppView: View {
    @StateObject private var router = AppRouter()
    var body: some View {
        NavigationStack(path: $router.path) {
            OrderListView()
                .navigationDestination(for: OrderRoute.self) { route in
                    switch route {
                    case .detail(let id): OrderDetailView(id: id)
                    }
                }
        }
    }
}
```

### Bad — Navigation logic scattered across ViewControllers
```swift
orderListVC.onItemTap = { id in
    let detailVC = OrderDetailVC(id: id)
    self.navigationController?.pushViewController(detailVC, animated: true)
}
// Deep links and testing are hard; back-stack is implicit
```
