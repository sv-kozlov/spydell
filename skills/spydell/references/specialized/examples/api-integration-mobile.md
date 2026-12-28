# Mobile app network client examples

[Back to the guide](../api-integration-mobile.md) · [License](../LICENSE.txt)

These excerpts come from the original English guide. The Good and Bad labels reflect the example author's assessment. The material includes deliberate mistakes for analysis. The code has not been tested in your project. Library choices, timeframes, and numbers in the examples impose no requirements.

### Good — Token refresh with mutex (Android/Kotlin)
```kotlin
class AuthInterceptor(private val tokenStorage: TokenStorage, private val authApi: AuthApi) : Interceptor {
    private val refreshMutex = Mutex()

    override fun intercept(chain: Interceptor.Chain): Response {
        val response = chain.proceed(chain.request().withBearerToken(tokenStorage.accessToken))
        if (response.code != 401) return response

        val newToken = runBlocking {
            refreshMutex.withLock {
                if (tokenStorage.isAccessTokenValid()) return@withLock tokenStorage.accessToken
                authApi.refresh(tokenStorage.refreshToken).also { tokenStorage.save(it) }
            }
        }
        return chain.proceed(chain.request().withBearerToken(newToken))
    }
}
```

### Bad — Parallel token refresh
```kotlin
if (response.code == 401) {
    val newToken = authApi.refresh(tokenStorage.refreshToken) // called N times in parallel
    tokenStorage.save(newToken)
}
// Refresh token is single-use; parallel calls invalidate each other → logged out
```

### Good — Sealed error taxonomy
```kotlin
sealed class ApiResult<out T> {
    data class Success<T>(val data: T) : ApiResult<T>()
    sealed class Failure : ApiResult<Nothing>() {
        data class Network(val cause: IOException) : Failure()
        data class Http(val code: Int, val errorBody: String?) : Failure()
        data class Domain(val code: String, val message: String) : Failure()
        data object Unknown : Failure()
    }
}
```

### Bad — Catching Throwable and returning null
```kotlin
suspend fun fetchOrders(): List<Order>? = try { api.getOrders().body() } catch (e: Throwable) { null }
// Caller cannot distinguish network error from empty body
```

### Good — iOS token refresh with actor
```swift
actor TokenRefresher {
    private var refreshTask: Task<String, Error>?
    func validToken(using authService: AuthService, storage: TokenStorage) async throws -> String {
        if storage.isAccessTokenValid() { return storage.accessToken }
        if let task = refreshTask { return try await task.value }
        let task = Task { try await authService.refresh(storage.refreshToken) }
        refreshTask = task
        defer { refreshTask = nil }
        let token = try await task.value
        storage.save(token)
        return token
    }
}
```

### Bad — Retry without jitter
```swift
for attempt in 1...3 {
    do { return try await fetchOrders() }
    catch { try await Task.sleep(nanoseconds: UInt64(attempt) * 1_000_000_000) }
}
// All clients retry at the same time → server spike
```
