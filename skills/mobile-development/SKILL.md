---
name: mobile-development
description: Mobile development patterns for React Native and Flutter including navigation, state management, and responsive design
---

# Mobile Development

## React Native Lists: Why `FlatList`, Not `ScrollView` + `.map()`

```tsx
import { View, FlatList, StyleSheet } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

interface Product {
  id: string;
  name: string;
  price: number;
  image: string;
}

function ProductList({ products }: { products: Product[] }) {
  return (
    <SafeAreaView style={styles.container}>
      <FlatList
        data={products}
        keyExtractor={(item) => item.id}
        renderItem={({ item }) => <ProductCard product={item} />}
        contentContainerStyle={styles.list}
        ItemSeparatorComponent={() => <View style={styles.separator} />}
        ListEmptyComponent={<EmptyState message="No products found" />}
        initialNumToRender={10}
        maxToRenderPerBatch={10}
        windowSize={5}
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#fff" },
  list: { padding: 16 },
  separator: { height: 12 },
});
```

`<ScrollView>{items.map(...)}</ScrollView>` mounts and lays out every item up front — memory and initial render cost scale O(n) in the total list size, whether the user ever scrolls past item 5 or not. `FlatList` virtualizes: it only mounts items inside the current viewport plus a `windowSize`-multiple buffer above/below it, and recycles/unmounts items that scroll far enough away. Rendering cost becomes roughly O(visible items), independent of how many thousand rows the data actually has — the same amortized-constant-per-frame idea behind `RecyclerView` on Android or `UITableView` cell reuse on iOS. `initialNumToRender` controls the first paint's item count (keep it just above one screenful), `maxToRenderPerBatch` caps how many items mount per fill batch as the user scrolls, and `windowSize` (in multiples of viewport height) controls how large the mounted buffer around the visible area is — larger values trade more memory/CPU for less chance of a user scrolling faster than new items can mount ("blank cell flash").

## React Native Navigation

```tsx
import { NavigationContainer } from "@react-navigation/native";
import { createNativeStackNavigator } from "@react-navigation/native-stack";
import { createBottomTabNavigator } from "@react-navigation/bottom-tabs";

type RootStackParams = {
  Tabs: undefined;
  ProductDetail: { productId: string };
  Cart: undefined;
};

const Stack = createNativeStackNavigator<RootStackParams>();
const Tab = createBottomTabNavigator();

function TabNavigator() {
  return (
    <Tab.Navigator screenOptions={{ headerShown: false }}>
      <Tab.Screen name="Home" component={HomeScreen} />
      <Tab.Screen name="Search" component={SearchScreen} />
      <Tab.Screen name="Profile" component={ProfileScreen} />
    </Tab.Navigator>
  );
}

function App() {
  return (
    <NavigationContainer>
      <Stack.Navigator>
        <Stack.Screen name="Tabs" component={TabNavigator} options={{ headerShown: false }} />
        <Stack.Screen name="ProductDetail" component={ProductDetailScreen} />
        <Stack.Screen name="Cart" component={CartScreen} options={{ presentation: "modal" }} />
      </Stack.Navigator>
    </NavigationContainer>
  );
}
```

`createNativeStackNavigator<RootStackParams>()` types every screen's route params at the generic level, so `navigation.navigate('ProductDetail', { productId })` is checked against `RootStackParams['ProductDetail']` at compile time — a typo'd param name or a missing required param is a build error, not a runtime `undefined`. Nesting a tab navigator inside a stack screen (`headerShown: false` on both layers) is the standard way to combine bottom tabs with pushable detail screens without a doubled header bar.

## Flutter Widget Composition

```dart
class ProductCard extends StatelessWidget {
  final Product product;
  final VoidCallback onTap;

  const ProductCard({
    super.key,
    required this.product,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Card(
        elevation: 2,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            ClipRRect(
              borderRadius: const BorderRadius.vertical(top: Radius.circular(8)),
              child: Image.network(
                product.imageUrl,
                height: 200,
                width: double.infinity,
                fit: BoxFit.cover,
                errorBuilder: (_, __, ___) => const Icon(Icons.broken_image, size: 64),
              ),
            ),
            Padding(
              padding: const EdgeInsets.all(12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(product.name, style: Theme.of(context).textTheme.titleMedium),
                  const SizedBox(height: 4),
                  Text("\$${product.price.toStringAsFixed(2)}",
                      style: Theme.of(context).textTheme.bodyLarge),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
```

`StatelessWidget` is the right base class here — `ProductCard` derives everything it renders from its constructor arguments and holds no internal state, so there is nothing for a `State` object's lifecycle to manage. `errorBuilder` on `Image.network` matters in production: without it, a failed image request (bad URL, offline, 404) leaves a red error box on screen; the fallback icon degrades gracefully instead.

## Responsive Layout

```tsx
import { useWindowDimensions } from "react-native";

function useResponsive() {
  const { width } = useWindowDimensions();
  return {
    isPhone: width < 768,
    isTablet: width >= 768 && width < 1024,
    isDesktop: width >= 1024,
    columns: width < 768 ? 1 : width < 1024 ? 2 : 3,
  };
}

function ProductGrid({ products }: { products: Product[] }) {
  const { columns } = useResponsive();

  return (
    <FlatList
      data={products}
      numColumns={columns}
      key={columns}
      keyExtractor={(item) => item.id}
      renderItem={({ item }) => (
        <View style={{ flex: 1, maxWidth: `${100 / columns}%`, padding: 8 }}>
          <ProductCard product={item} />
        </View>
      )}
    />
  );
}
```

`useWindowDimensions` re-renders on rotation/window resize, so `columns` recomputes live — but `FlatList` computes its row-wrapping layout once from the `numColumns` it mounted with, and changing that prop in place doesn't reflow existing rows. `key={columns}` is the fix: changing the `key` forces React to unmount the old `FlatList` and mount a fresh one whenever `columns` changes, rather than trying to update an instance that can't reshape itself. This is the same "remount via key" technique used generally to force-reset a stateful component, applied to a specific documented `FlatList` limitation.

## Platform-Specific Code

```tsx
import { Platform } from "react-native";

const styles = StyleSheet.create({
  shadow: Platform.select({
    ios: {
      shadowColor: "#000",
      shadowOffset: { width: 0, height: 2 },
      shadowOpacity: 0.1,
      shadowRadius: 4,
    },
    android: {
      elevation: 4,
    },
    default: {},
  }),
});
```

iOS and Android have no shared shadow API — iOS composites a layer shadow from color/offset/opacity/radius, Android derives a shadow from a Material `elevation` value — so `Platform.select` picks the right implementation for the running OS at call time. This is the **Strategy pattern** applied to platform capability: the calling code (`styles.shadow`) doesn't know or care which concrete implementation backs it, it just gets "the correct shadow strategy for this device," decided once per platform rather than branched on inline everywhere shadows are used.

## Anti-Patterns

- `<ScrollView>` with `.map()` for a dynamic or potentially-large list — use `FlatList`/`SectionList` so cost scales with what's on screen, not total data size
- Global store (Redux/Zustand/etc.) for state that's only ever read by one screen — colocate it in that screen instead and reserve the global store for genuinely cross-screen state
- Ignoring safe-area insets (notch, status bar, home indicator) — content renders under the OS chrome on affected devices
- Defining style objects inline in `renderItem`/`render()` — a new object every render defeats `StyleSheet.create`'s benefit of a stable, pre-processed style reference and can break shallow-equality checks in memoized children
- Running heavy synchronous computation directly on the JS thread during a gesture or animation — it blocks event handling and animation callbacks that also run on that thread; `InteractionManager.runAfterInteractions` *defers* the work until after animations settle (it doesn't move it to another thread — genuinely parallel work needs a native module, a Web Worker equivalent, or a JSI-based library)
- Fighting platform UX conventions (disabling iOS's edge-swipe-back gesture, ignoring Android's hardware back button) instead of wiring into them

## Checklist

- [ ] `FlatList`/`SectionList` used for every scrollable collection, each with a stable `keyExtractor`
- [ ] Navigation params typed end-to-end so `navigate()` calls are checked at compile time
- [ ] Safe area insets handled via `SafeAreaView` or `useSafeAreaInsets`
- [ ] Styles defined with `StyleSheet.create`, not recreated as inline objects per render
- [ ] Layouts adapt across phone/tablet/desktop breakpoints, with `FlatList` remounted (`key`) when `numColumns` changes
- [ ] Platform divergence handled with `Platform.select`/`Platform.OS`, not duplicated component trees
- [ ] Images have explicit loading and error states, not just a bare `src`/`network` URL
- [ ] CPU-heavy work is deferred (`InteractionManager`) or moved off the JS thread, not run inline during interaction
