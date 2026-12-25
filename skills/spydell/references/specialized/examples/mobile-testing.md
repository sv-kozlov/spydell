# Mobile app testing examples

[Back to the guide](../mobile-testing.md) · [License](../LICENSE.txt)

These excerpts come from the original English guide. The Good and Bad labels reflect the example author's assessment. The material includes deliberate mistakes for analysis. The code has not been tested in your project. Library choices, timeframes, and numbers in the examples impose no requirements.

### Good — ViewModel unit test with Turbine and fake
```kotlin
@Test fun `initial load emits items`() = runTest {
    fakeRepo.emit(listOf(Order("1", "Coffee")))
    vm.state.test {
        val loading = awaitItem(); assertTrue(loading.isLoading)
        vm.load()
        val ready = awaitItem(); assertEquals(1, ready.items.size)
        cancelAndIgnoreRemainingEvents()
    }
}
```

### Bad — ViewModel test with real dispatcher and real DB
```kotlin
// RealOrderRepository(db, api) + delay(500) — flaky timing; not portable to CI
```

### Good — Lazy SDK initialization after first frame
```kotlin
override fun onCreate() {
    super.onCreate()
    initCritical()           // Firebase, Crashlytics
    doAfterFirstDraw {
        initAnalytics()      // not needed before first frame
        initImageLoader()
    }
}
```

### Bad — All SDKs initialized synchronously in Application.onCreate
```kotlin
// ThirdPartyAnalytics.init + AnotherSdk.init + MapsSdk.init → 260+ ms blank screen
```

### Good — Compose recomposition scope reduction
```kotlin
@Composable
fun OrderList(items: List<Order>, onItemClick: (String) -> Unit) {
    LazyColumn {
        items(items, key = { it.id }) { order ->
            val onClick = remember(order.id) { { onItemClick(order.id) } }
            OrderItem(order, onClick)
        }
    }
}
```
Stable key + remembered lambda: only changed items recompose, not the whole list.

### Bad — Inline lambda causing full recomposition
```kotlin
LazyColumn {
    items(orders) { order ->
        OrderItem(order, onItemClick = { vm.select(order.id) }) // new lambda every recomposition
    }
}
```

### Good — LeakCanary in debug build only
```kotlin
// app/build.gradle.kts
dependencies {
    debugImplementation("com.squareup.leakcanary:leakcanary-android:2.x")
}
// No other setup needed; auto-installs in debug builds
```

### Bad — Activity context in singleton
```kotlin
object ImageCache {
    lateinit var context: Context  // Activity stored statically → memory leak
}
```
