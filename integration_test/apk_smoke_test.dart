import 'package:aurora/main.dart' as app;
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('cold launches and plans offline from the bundled dataset', (
    tester,
  ) async {
    app.main();
    await tester.pumpAndSettle();

    expect(
      find.text('Find a place or plan a route. Your guide works offline.'),
      findsOneWidget,
    );
    await tester.tap(find.text('Plan').last);
    await tester.pumpAndSettle();

    expect(find.text('Journey planner'), findsOneWidget);
    expect(find.text('Blue line'), findsOneWidget);
  });
}
